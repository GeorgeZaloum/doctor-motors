"""Operations, portability and data-safety rules for check_production.py.

Kept in its own file so check_production.py stays readable. `OpsMixin` is mixed into
`check_production.Checker`; it only uses `self.root`, `self.add`, `self.parse`,
`self.prod_settings_text` and `self.notes`.

Covers what makes a backend survive its first months in production rather than its first
request: it runs the same on the Linux server as on the developer's Windows machine, it can
be observed when something goes wrong, every change passes a gate before it ships, and data
is not lost or corrupted by a double click or a careless migration.
"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

from check_boundaries import Analyzer as _MM, call_name, iter_py

OPS_RULES = {
    "PR301": ("operations", "No Dockerfile - production environment not reproducible"),
    "PR302": ("operations", "Container or process file starts the development server"),
    "PR303": ("operations", "Container runs as root"),
    "PR304": ("operations", "No health / readiness endpoint"),
    "PR305": ("operations", "No LOGGING configuration"),
    "PR306": ("operations", "No error tracking"),
    "PR307": ("operations", "No request id / correlation id"),
    "PR308": ("operations", "No CI pipeline"),
    "PR309": ("operations", "CI pipeline skips a gate"),
    "PR310": ("operations", "Dependencies not pinned"),
    "PR311": ("operations", "Text file opened without an explicit encoding"),
    "PR312": ("operations", "Windows path written in the code"),
    "PR313": ("operations", "Shell script / Dockerfile with Windows line endings"),
    "PR314": ("operations", "Only Windows scripts to run the project"),
    "PR315": ("operations", "Windows-only API in application code"),
    "PR316": ("operations", "Import whose letter case does not match the file"),
    "PR401": ("data", "Money operation without an idempotency key"),
    "PR402": ("data", "Destructive operation in the latest migration"),
    "PR403": ("data", "NOT NULL column added without a default"),
    "PR404": ("data", "No backup / restore procedure"),
    "PR405": ("data", "Sensitive identifier stored as plain text"),
    "PR406": ("data", "32-bit primary keys"),
}

CI_FILES = (".github/workflows/*.yml", ".github/workflows/*.yaml", ".gitlab-ci.yml", "azure-pipelines.yml",
            "Jenkinsfile", "bitbucket-pipelines.yml", ".circleci/config.yml", ".woodpecker.yml")
ERROR_TRACKERS = ("sentry_sdk", "sentry-sdk", "rollbar", "bugsnag", "opentelemetry", "newrelic",
                  "elasticapm", "elastic-apm", "honeybadger", "datadog", "ddtrace")
REQUEST_ID_RE = re.compile(r"(?i)(request[_-]?id|correlation[_-]?id|x-request-id|trace[_-]?id)")
HEALTH_RE = re.compile(r"""['"][^'"\n]*\b(health|healthz|ready|readyz|live|livez|ping)\b[^'"\n]*['"]""", re.I)
WIN_PATH_RE = re.compile(r"^[A-Za-z]:[\\/]|^\\\\[A-Za-z]")
MONEY_RE = re.compile(r"(?i)^(pay|charge|checkout|capture|refund|transfer|payout|withdraw|deposit|"
                      r"place_order|create_payment|record_payment|settle)")
SENSITIVE_RE = re.compile(r"(?i)(national_id|nationalid|ssn|social_security|passport|iban|card_number|"
                          r"cardnumber|pan$|tax_id|cvv|bank_account)")
DESTRUCTIVE_OPS = {"RemoveField", "DeleteModel", "RenameField", "RenameModel", "AlterModelTable"}
TEXT_FIELDS = {"CharField", "TextField", "SlugField", "EmailField", "URLField"}
WINDOWS_MODULES = {"winreg", "_winreg", "msvcrt", "winsound", "win32api", "win32con", "pywintypes"}


def _text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


class OpsMixin:
    # ---- where to look ---------------------------------------------------- #
    def repo_roots(self) -> list[Path]:
        """The project root and its parents up to the repository root (CI and Docker files often
        live next to `backend/`, not inside it). At most three levels, never past a .git."""
        chain, cur = [self.root], self.root
        if (cur / ".git").exists():
            return chain
        for _ in range(3):
            cur = cur.parent
            if cur == chain[-1]:
                break
            chain.append(cur)
            if (cur / ".git").exists():
                return chain
        return [self.root]           # no repository found above: stay inside the project

    def find_files(self, patterns) -> list[Path]:
        found = []
        for base in self.repo_roots():
            for pat in patterns:
                found.extend(p for p in base.glob(pat) if p.is_file())
        return sorted(set(found))

    # ---- per Python file -------------------------------------------------- #
    def check_portability(self, path: Path, tree, dirs, stem):
        self.code_text_parts.append(_text(path))
        open_lines, seen = [], set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fname = call_name(node)
                kws = {kw.arg for kw in node.keywords if kw.arg}
                if fname in ("open", "read_text", "write_text") and "encoding" not in kws:
                    mode = next((kw.value for kw in node.keywords if kw.arg == "mode"), None)
                    if mode is None and fname == "open" and len(node.args) > 1:
                        mode = node.args[1]
                    m = mode.value if isinstance(mode, ast.Constant) and isinstance(mode.value, str) else ""
                    is_builtin_open = fname == "open" and isinstance(node.func, ast.Name)
                    if "b" not in m and (is_builtin_open or fname in ("read_text", "write_text")):
                        open_lines.append(node.lineno)
                owner = ast.unparse(node.func.value) if isinstance(node.func, ast.Attribute) else ""
                args = " ".join(a.value.lower() for a in node.args
                                if isinstance(a, ast.Constant) and isinstance(a.value, str))
                if (owner == "os" and fname == "startfile") or (owner == "os" and fname == "system"
                                                               and args.strip() in ("cls", "pause")) \
                        or (owner == "subprocess" and re.search(r"\b(cmd(\.exe)?|powershell|pwsh)\b", args)):
                    self.add("PR315", "warning", path, node.lineno,
                             f"`{ast.unparse(node.func)}({args})` only works on Windows; the server runs Linux.")
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
                if any(n.split(".")[0] in WINDOWS_MODULES for n in names):
                    self.add("PR315", "warning", path, node.lineno,
                             f"imports `{names[0]}`, which exists only on Windows; the server runs Linux.")
                if isinstance(node, ast.ImportFrom):
                    self.check_import_case(path, node)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) \
                    and WIN_PATH_RE.match(node.value) and node.lineno not in seen:
                seen.add(node.lineno)
                self.add("PR312", "warning", path, node.lineno,
                         f"`{node.value[:40]}` is a Windows path; it does not exist on the Linux server. "
                         f"Build paths from BASE_DIR / settings / environment with pathlib.")
        if open_lines:
            lines = ", ".join(map(str, open_lines[:6])) + (" ..." if len(open_lines) > 6 else "")
            self.add("PR311", "warning", path, open_lines[0],
                     f"{len(open_lines)} text read/write(s) without `encoding=` (lines {lines}). Windows "
                     f"defaults to cp1252/cp1256, Linux to UTF-8: Arabic text written on one breaks on the "
                     f"other. Pass encoding=\"utf-8\".")
        # money operations (for PR401) and sensitive fields (PR405)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and MONEY_RE.search(node.name) \
                    and (stem in ("services", "service", "views", "api") or "services" in dirs
                         or stem.endswith("_service")):
                self.money_functions.append((path, node.lineno, node.name))
            if (stem == "models" or "models" in dirs) and isinstance(node, ast.Assign) \
                    and isinstance(node.value, ast.Call) and call_name(node.value) in ("CharField", "TextField") \
                    and any(isinstance(t, ast.Name) and SENSITIVE_RE.search(t.id) for t in node.targets):
                name = next(t.id for t in node.targets if isinstance(t, ast.Name))
                self.add("PR405", "warning", path, node.lineno,
                         f"`{name}` stores a sensitive identifier as plain text; a database leak exposes it "
                         f"directly. Encrypt the field (e.g. django-cryptography / pgcrypto) or keep only "
                         f"the last digits plus a token from the provider.")

    def check_import_case(self, path: Path, node: ast.ImportFrom):
        """`from .Models import X` works on Windows (case-insensitive) and fails on Linux."""
        if node.level:
            base = path.parent
            for _ in range(node.level - 1):
                base = base.parent
            parts = (node.module or "").split(".") if node.module else []
        else:
            parts = (node.module or "").split(".")
            base = self.root
            if not parts or not parts[0]:
                return
            try:
                entries = {e.lower(): e for e in os.listdir(base)}
            except OSError:
                return
            first = parts[0]
            hit = entries.get(first.lower()) or entries.get(first.lower() + ".py")
            if hit is None:
                return                       # third-party / stdlib
        cur = base
        for i, part in enumerate(parts):
            try:
                entries = os.listdir(cur)
            except OSError:
                return
            exact = part in entries or f"{part}.py" in entries
            folded = {e.lower(): e for e in entries}
            actual = folded.get(part.lower()) or folded.get(part.lower() + ".py")
            if exact:
                cur = cur / part
                continue
            if actual:
                self.add("PR316", "error", path, node.lineno,
                         f"imports `{part}` but the file on disk is `{actual}`. Windows ignores letter case, "
                         f"Linux does not: this import fails on the server. Match the case exactly.")
            return

    # ---- project level ---------------------------------------------------- #
    def check_operations(self):
        code = "\n".join(self.code_text_parts)
        dockerfiles = self.find_files(("Dockerfile", "Dockerfile.*", "*/Dockerfile", "docker/Dockerfile*"))
        compose = self.find_files(("docker-compose*.yml", "docker-compose*.yaml", "compose*.yml", "compose*.yaml"))
        procfiles = self.find_files(("Procfile",))
        if not dockerfiles:
            self.add("PR301", "warning", self.root, 0,
                     "no Dockerfile: the server's environment (Linux, Python version, system libraries) is "
                     "rebuilt by hand and differs from the developer's Windows machine. A Dockerfile + "
                     "compose file makes 'works on my machine' the same as 'works on the server'.")
        for f in dockerfiles + compose + procfiles:
            text = _text(f)
            m = re.search(r"manage\.py\s+runserver|flask\s+run|uvicorn[^\n]*--reload", text)
            if m:
                line = text[:m.start()].count("\n") + 1
                self.add("PR302", "error", f, line,
                         f"`{m.group(0)}` starts the development server - single process, auto-reload, "
                         f"not hardened. Use gunicorn/uvicorn workers.")
        for f in dockerfiles:
            if not re.search(r"(?mi)^\s*USER\s+(?!root\b)\S+", _text(f)):
                self.add("PR303", "warning", f, 0,
                         "the container runs as root: any code-execution bug owns the whole container. "
                         "Create an unprivileged user and switch to it with `USER`.")
        for f in self.find_files(("*.sh", "*/*.sh", "docker/*", "Dockerfile*", "*/Dockerfile*")):
            if f.suffix in ("", ".sh") and b"\r\n" in f.read_bytes():
                self.add("PR313", "error", f, 0,
                         "Windows line endings (CRLF): on Linux the shebang becomes `/bin/sh\\r` and the "
                         "container fails to start with a confusing 'not found'. Convert to LF and add "
                         "`*.sh text eol=lf` to .gitattributes.")
        win_scripts = self.find_files(("*.bat", "*.cmd", "*.ps1"))
        nix_ways = self.find_files(("*.sh", "Makefile", "justfile", "Procfile")) + compose + dockerfiles
        if win_scripts and not nix_ways:
            self.add("PR314", "warning", win_scripts[0], 0,
                     f"the project is started with {', '.join(p.name for p in win_scripts[:3])} only; none of "
                     f"them runs on a Linux server. Add a compose file / Makefile / .sh equivalent.")
        url_text = "\n".join(_text(p) for p in iter_py(self.root)
                             if p.stem.startswith("urls") or p.stem in ("routes", "routers", "router", "health"))
        if not HEALTH_RE.search(url_text) and not re.search(r"health_check|django_health_check", code):
            self.add("PR304", "warning", self.root, 0,
                     "no health/readiness endpoint: the load balancer cannot tell a dead or starting "
                     "instance from a healthy one. Add /health/ (process up) and /ready/ (database and "
                     "cache reachable).")
        if self.settings_files and not re.search(r"(?m)^\s*LOGGING\b\s*(=|\[|\.update)", self.prod_settings_text):
            self.add("PR305", "warning", self.settings_files[0], 0,
                     "no LOGGING setting: production errors go to Django's defaults and are easy to lose. "
                     "Log to stdout in JSON with level, logger, request id; let the platform collect it.")
        deps_text = "\n".join(_text(p).lower() for p in self.find_files(
            ("requirements*.txt", "requirements/*.txt", "*/requirements*.txt", "pyproject.toml", "Pipfile")))
        if not any(t in code or t in deps_text for t in ERROR_TRACKERS):
            self.add("PR306", "warning", self.root, 0,
                     "no error tracking (Sentry or similar): with thousands of users an exception you do not "
                     "see is an exception you never fix. Report errors with the request id and user id.")
        if not REQUEST_ID_RE.search(code):
            self.add("PR307", "warning", self.root, 0,
                     "no request id: when one request crosses several modules (and events), nothing ties "
                     "its log lines together. Add a middleware that reads/creates X-Request-ID, puts it in "
                     "every log record and returns it in the response.")
        ci = self.find_files(CI_FILES)
        if not ci:
            self.add("PR308", "warning", self.root, 0,
                     "no CI pipeline: nothing stops a change that breaks a test, a boundary or a security "
                     "rule from shipping. Run tests + both checkers + pip-audit on every push.")
        else:
            text = "\n".join(_text(p).lower() for p in ci)
            missing = [name for name, pat in (
                ("tests", r"pytest|manage\.py\s+test|unittest|tox"),
                ("dependency audit", r"pip-audit|pip_audit|safety\s+check|safety\s+scan|osv-scanner|dependabot"),
                ("architecture + production checkers", r"check_boundaries|check_production|test_architecture"),
                ("lint / types", r"ruff|flake8|pylint|mypy|pyright"),
            ) if not re.search(pat, text)]
            if missing:
                self.add("PR309", "warning", ci[0], 0,
                         f"CI does not run: {', '.join(missing)}. Each is a gate a change must pass before it "
                         f"is merged.")
        self.check_pins()

    def check_pins(self):
        reqs = self.find_files(("requirements.txt", "requirements/*.txt", "*/requirements.txt",
                                "requirements-prod.txt", "requirements/prod*.txt"))
        locks = self.find_files(("poetry.lock", "uv.lock", "Pipfile.lock", "pdm.lock", "requirements*.lock",
                                 "*/poetry.lock", "*/uv.lock"))
        if not reqs or locks:
            return
        loose = []
        for f in reqs:
            for raw in _text(f).splitlines():
                line = raw.split("#")[0].strip()
                if not line or line.startswith(("-", "git+", "http")):
                    continue
                if "==" not in line and "@" not in line:
                    loose.append(re.split(r"[<>=!~\[; ]", line)[0])
        if loose:
            self.add("PR310", "warning", reqs[0], 0,
                     f"{len(loose)} dependencies are not pinned ({', '.join(loose[:5])}"
                     f"{' ...' if len(loose) > 5 else ''}): the server can install a different version than "
                     f"the one you tested. Pin with == or use a lock file (pip-tools / uv / poetry).")

    def check_data_safety(self):
        code = "\n".join(self.code_text_parts)
        if self.money_functions and not re.search(r"(?i)idempot", code):
            names = ", ".join(f"`{n}`" for _, _, n in self.money_functions[:4])
            path, line, _ = self.money_functions[0]
            self.add("PR401", "warning", path, line,
                     f"money operations ({names}) and no idempotency handling anywhere. A double click, a "
                     f"retry after a timeout or a replayed webhook charges twice. Accept an "
                     f"Idempotency-Key, store it with a unique constraint, return the first result on repeat.")
        self.check_latest_migrations()
        backup_files = self.find_files(("*.sh", "*/*.sh", "*.md", "docs/*.md", "*.yml", "*.yaml", "*/*.yml",
                                        "Makefile", "*/management/commands/*.py"))
        backup_hits = [p for p in backup_files if re.search(r"(?i)pg_dump|pg_basebackup|wal-g|pgbackrest|"
                                                            r"barman|dbbackup|backup", _text(p))]
        backup_hits += [p for p in iter_py(self.root) if "backup" in p.stem.lower()]
        if not backup_hits:
            self.add("PR404", "warning", self.root, 0,
                     "no backup or restore procedure anywhere in the repository. Schedule pg_dump / WAL "
                     "archiving off the server, and write down - and once actually perform - the restore.")
        if re.search(r"DEFAULT_AUTO_FIELD\s*=\s*['\"]django\.db\.models\.AutoField['\"]",
                     self.prod_settings_text):
            self.add("PR406", "warning", self.settings_files[0], 0,
                     "`DEFAULT_AUTO_FIELD = AutoField` gives 32-bit ids (max ~2.1 billion); high-volume "
                     "tables (events, notifications, ledger lines) can run out. Use BigAutoField.")

    def check_latest_migrations(self):
        latest: dict[Path, Path] = {}
        for p in iter_py(self.root):
            if p.parent.name == "migrations" and re.match(r"\d{4}_", p.name):
                cur = latest.get(p.parent)
                if cur is None or p.name > cur.name:
                    latest[p.parent] = p
        for mig in latest.values():
            tree = self.parse(mig)
            if tree is None:
                continue
            new_models = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and call_name(node) == "CreateModel":
                    for kw in node.keywords:
                        if kw.arg == "name" and isinstance(kw.value, ast.Constant):
                            new_models.add(str(kw.value.value).lower())
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                op = call_name(node)
                if op in DESTRUCTIVE_OPS:
                    self.add("PR402", "warning", mig, node.lineno,
                             f"`{op}` in the newest migration. During a rolling deploy the old code is still "
                             f"running and still uses it. Expand/contract: ship code that stops using it "
                             f"first, drop or rename in a later release - and take a backup before.")
                elif op == "AddField":
                    kws = {kw.arg: kw.value for kw in node.keywords}
                    model = kws.get("model_name")
                    if isinstance(model, ast.Constant) and str(model.value).lower() in new_models:
                        continue
                    field = kws.get("field")
                    if isinstance(field, ast.Call):
                        fk = {kw.arg: kw.value for kw in field.keywords}
                        nullable = isinstance(fk.get("null"), ast.Constant) and fk["null"].value is True
                        # a blank text column gets '' for existing rows (Django's effective default)
                        blank_text = call_name(field) in TEXT_FIELDS and isinstance(fk.get("blank"), ast.Constant) \
                            and fk["blank"].value is True
                        if not (nullable or blank_text) and "default" not in fk and "db_default" not in fk \
                                and "preserve_default" not in kws and call_name(field) != "ManyToManyField":
                            self.add("PR403", "warning", mig, node.lineno,
                                     "NOT NULL column added without a default: fails on a table with rows, "
                                     "or rewrites/locks a large table. Add it nullable (or with db_default), "
                                     "backfill, then make it NOT NULL.")
