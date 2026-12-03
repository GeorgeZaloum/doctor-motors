#!/usr/bin/env python3
"""Production-readiness checker for Python backends: security, performance at scale,
operations (Docker / Linux portability / observability / CI) and data safety.

The companion of check_boundaries.py. That script scores the ARCHITECTURE (are the modules
independent?); this one scores whether the same code is safe to expose and ready for load
(thousands of concurrent users). The two scores are separate on purpose: a project can be a
perfect modular monolith and still ship DEBUG=True, and fixing that must never be "paid for"
by loosening a boundary.

Standard library only. Reads the source tree with `ast`; never imports or runs the project.

    python check_production.py <project_root> [--json] [--min-score 90] [--config prodcheck.json]

Exit code: 0 = pass, 1 = fail (score below the minimum, or any security error),
2 = could not analyse (bad path or config).

The score is a CEILING, not a verdict: object-level authorisation, cache invalidation, query
plans and real throughput cannot be seen statically. references/production.md has the
judgement checklist and the load-test step that can only lower the number.

Regression tests: ../tests/test_check_production.py - run them after any change.
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_boundaries import (  # noqa: E402  (sibling script, shared helpers)
    DEFAULTS as MM_DEFAULTS, HTTP_IMPORTS, NOT_HTTP_STEMS, SERVICE_NAMES, Analyzer as _MM,
    call_name, is_service_name, iter_py, matches,
)
from ops_rules import OPS_RULES, OpsMixin  # noqa: E402

DEFAULTS = {
    "dev_settings": ["dev", "local", "development", "test", "tests", "testing", "ci"],
    "allow": [],          # [{"rules": ["PR106"], "path": "apps/accounts/*", "reason": "..."}]
    "min_score": 90,
}

CATEGORIES = {
    "security": ("Security", 40),
    "performance": ("Performance & scale", 25),
    "operations": ("Operations & portability", 20),
    "data": ("Data safety", 15),
}
WEIGHTS = {
    "security": {"error": 10, "warning": 3},
    "performance": {"error": 6, "warning": 2},
    "operations": {"error": 5, "warning": 2},
    "data": {"error": 5, "warning": 2},
}
HARD_GATE_CATEGORIES = ("security",)

RULES = {
    "PR101": ("security", "DEBUG can be on in production"),
    "PR102": ("security", "Secret written in the source"),
    "PR103": ("security", "ALLOWED_HOSTS accepts any host"),
    "PR104": ("security", "CORS allows every origin"),
    "PR105": ("security", "SQL built by string formatting"),
    "PR106": ("security", "AllowAny on an endpoint that is not obviously public"),
    "PR107": ("security", "DRF default permission leaves every endpoint open"),
    "PR108": ("security", "No rate limiting"),
    "PR109": ("security", "CSRF protection switched off"),
    "PR110": ("security", "Code execution / unsafe deserialisation"),
    "PR111": ("security", "TLS certificate verification switched off"),
    "PR112": ("security", "Secure cookie / HTTPS setting switched off"),
    "PR113": ("security", "Serializer exposes every model field"),
    "PR114": ("security", "mark_safe on dynamic content"),
    "PR115": ("security", "Weak password hasher"),
    "PR116": ("security", "Long-lived access token"),
    "PR201": ("performance", "List endpoint without pagination"),
    "PR202": ("performance", "Query or single-item call inside a loop (N+1)"),
    "PR203": ("performance", "SQLite configured for production"),
    "PR204": ("performance", "Database connections not reused"),
    "PR205": ("performance", "No shared cache"),
    "PR206": ("performance", "Slow I/O inside the request"),
    "PR207": ("performance", "Outbound HTTP call without a timeout"),
    "PR208": ("performance", "time.sleep in application code"),
    "PR209": ("performance", "Id column without an index"),
    "PR210": ("performance", "No production application server"),
    "PR211": ("performance", "Every request wrapped in a transaction"),
    **OPS_RULES,
}

SECRET_NAME_RE = re.compile(r"(?i)(secret|passw(or)?d|passwd|api_?key|private_?key|access_?key|token|credential)")
NOT_SECRET_NAME_RE = re.compile(r"(?i)(header|prefix|type|name|field|url|path|class|lifetime|timeout|length|"
                                r"hashers|validators|model|backend|serializer|claim|endpoint|param|label|"
                                r"min|max|expir|ttl|age|rotate|blacklist|_id$|_ids$)")
PUBLIC_NAME_RE = re.compile(r"(?i)(login|logout|register|signup|sign_up|token|refresh|password|reset|health|"
                            r"ping|status|public|otp|verify|activate|confirm|invit|webhook|docs|schema|swagger|home|index|root)")
DANGEROUS_ATTR_CALLS = {("pickle", "loads"), ("pickle", "load"), ("marshal", "loads"), ("os", "system"),
                        ("os", "popen"), ("dill", "loads"), ("shelve", "open")}
LIST_BASES = {"ListAPIView", "ListCreateAPIView", "ModelViewSet", "ReadOnlyModelViewSet", "ListModelMixin"}
HTTP_CLIENTS = {"requests", "httpx"}
HTTP_VERBS = {"get", "post", "put", "patch", "delete", "head", "options", "request"}
MAIL_CALLS = {"send_mail", "send_mass_mail", "mail_admins", "mail_managers"}
ID_FIELD_TYPES = {"BigIntegerField", "IntegerField", "PositiveIntegerField", "PositiveBigIntegerField",
                  "UUIDField", "CharField"}
WEAK_HASHERS = ("MD5", "SHA1", "Unsalted", "Crypt")
SERVER_PACKAGES = ("gunicorn", "uvicorn", "daphne", "hypercorn", "waitress", "granian", "mod_wsgi", "mod-wsgi")
BACKGROUND_DIRS = {"tasks", "jobs", "workers", "worker", "management", "scripts", "commands"}
BACKGROUND_STEMS = {"tasks", "jobs", "worker", "workers", "celery", "cron", "scheduler"}


class UsageError(Exception):
    pass


@dataclass
class Finding:
    rule: str
    severity: str        # error | warning | info | accepted
    file: str
    line: int
    message: str
    category: str = ""
    reason: str = ""

    def as_dict(self):
        return {k: v for k, v in self.__dict__.items() if v not in ("", None)}


def const_str(node) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def is_true(node) -> bool:
    return isinstance(node, ast.Constant) and node.value is True


def is_false(node) -> bool:
    return isinstance(node, ast.Constant) and node.value is False


def target_names(node) -> list[str]:
    out = []
    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
    for t in targets:
        if isinstance(t, ast.Name):
            out.append(t.id)
        elif isinstance(t, ast.Attribute):
            out.append(t.attr)
    return out


def dict_keys(node) -> dict[str, ast.AST]:
    if not isinstance(node, ast.Dict):
        return {}
    return {const_str(k): v for k, v in zip(node.keys, node.values) if const_str(k)}


def dotted(node) -> str:
    try:
        return ast.unparse(node)
    except Exception:
        return ""


def builds_string(node) -> bool:
    """f-string with values, `"..." % x`, `"..." + x`, or `"...".format(...)`."""
    if isinstance(node, ast.JoinedStr):
        return any(isinstance(v, ast.FormattedValue) for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mod, ast.Add)):
        return any(isinstance(n, (ast.Constant, ast.JoinedStr)) and (const_str(n) is not None or
                   isinstance(n, ast.JoinedStr)) for n in (node.left, node.right)) and not (
            const_str(node.left) is not None and const_str(node.right) is not None)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return const_str(node.func.value) is not None
    return False


class Checker(OpsMixin):
    def __init__(self, root: Path, cfg: dict):
        self.root = root
        self.cfg = cfg
        self.findings: list[Finding] = []
        self.notes: list[str] = []
        self.http_names = set(MM_DEFAULTS["http_files"])
        # project-level facts gathered while walking, judged at the end
        self.uses_drf = False
        self.drf_keys: dict[str, tuple[Path, ast.AST]] = {}
        self.drf_location: tuple[Path, int] | None = None
        self.settings_files: list[Path] = []
        self.prod_settings_text = ""
        self.throttle_in_code = False
        self.list_views: list[tuple[Path, int, str, bool]] = []
        self.unindexed: dict[tuple[Path, int, str], list[str]] = defaultdict(list)
        self.databases_seen = False
        self.code_text_parts: list[str] = []
        self.money_functions: list[tuple[Path, int, str]] = []

    # ---- helpers ---------------------------------------------------------- #
    def rel(self, path: Path) -> str:
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:          # CI / Docker files next to the project, in the repository root
            return Path(os.path.relpath(path, self.root)).as_posix()

    def add(self, rule, severity, path, line, message):
        category = RULES[rule][0]
        reason = ""
        rel = self.rel(path) if isinstance(path, Path) else path
        if severity in ("error", "warning"):
            for entry in self.cfg["allow"]:
                if not str(entry.get("reason", "")).strip():
                    continue
                if entry.get("rules") and rule not in entry["rules"]:
                    continue
                if not fnmatch.fnmatch(rel, entry.get("path", "*")):
                    continue
                severity, reason = "accepted", entry["reason"]
                break
        self.findings.append(Finding(rule, severity, rel, line, message, category, reason))

    def is_settings(self, path: Path) -> bool:
        parts = path.relative_to(self.root).parts
        return path.stem == "settings" or path.stem.startswith("settings_") or "settings" in parts[:-1]

    def is_dev_settings(self, path: Path) -> bool:
        stem = path.stem.lower()
        dev = set(self.cfg["dev_settings"])
        return stem in dev or any(stem.endswith("_" + d) or stem.startswith(d + "_") for d in dev)

    def parse(self, path: Path):
        try:
            return ast.parse(path.read_text(encoding="utf-8-sig", errors="replace"), filename=str(path))
        except SyntaxError as exc:
            self.notes.append(f"could not parse {self.rel(path)}: {exc.msg} (line {exc.lineno})")
            return None

    # ---- walk ------------------------------------------------------------- #
    def run(self):
        for path in iter_py(self.root):
            parts = path.relative_to(self.root).parts
            dirs, stem = parts[:-1], path.stem
            if "migrations" in dirs or _MM.is_test(dirs, stem):
                continue
            tree = self.parse(path)
            if tree is None:
                continue
            if self.is_settings(path):
                self.settings_files.append(path)
                self.check_settings(path, tree)
            self.check_code(path, tree, dirs, stem)
            self.check_portability(path, tree, dirs, stem)
        self.check_project()
        self.check_operations()
        self.check_data_safety()
        return self

    # ---- settings --------------------------------------------------------- #
    def check_settings(self, path: Path, tree):
        dev = self.is_dev_settings(path)
        if not dev:
            self.prod_settings_text += path.read_text(encoding="utf-8-sig", errors="replace") + "\n"

        def cfg_rule(rule, severity, line, message):
            self.add(rule, "info" if dev else severity, path, line,
                     message + (" (development settings - fine there, make sure production overrides it)"
                                if dev else ""))

        parents = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}

        def conditional(node):
            while node in parents:
                node = parents[node]
                if isinstance(node, (ast.If, ast.Try)):
                    return True
            return False

        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and "rest_framework" == node.value:
                self.uses_drf = True
            if not isinstance(node, (ast.Assign, ast.AnnAssign)) or node.value is None:
                continue
            value = node.value
            for t in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == "REST_FRAMEWORK":
                    key = const_str(t.slice)
                    if key:
                        self.drf_keys[key] = (path, value)
            for name in target_names(node):
                if name == "DEBUG":
                    if is_true(value):
                        cfg_rule("PR101", "error", node.lineno,
                                 "`DEBUG = True`: tracebacks, settings and SQL are shown to anyone who "
                                 "triggers an error. Read it from the environment with a False default.")
                    elif isinstance(value, ast.Call) and self.env_default_truthy(value):
                        cfg_rule("PR101", "warning", node.lineno,
                                 "DEBUG comes from the environment but defaults to True, so a missing "
                                 "variable on the server turns debug on. Default to False.")
                elif name == "ALLOWED_HOSTS" and any(const_str(e) == "*" for e in getattr(value, "elts", [])):
                    cfg_rule("PR103", "warning", node.lineno,
                             "`ALLOWED_HOSTS` contains '*': Host-header attacks (poisoned password-reset "
                             "links, cache poisoning). List the real domains.")
                elif name in ("CORS_ALLOW_ALL_ORIGINS", "CORS_ORIGIN_ALLOW_ALL") and is_true(value):
                    cfg_rule("PR104", "warning", node.lineno,
                             f"`{name} = True`: any website can call this API from a user's browser. "
                             f"List the front-end origins in CORS_ALLOWED_ORIGINS.")
                elif name in ("SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE", "SECURE_SSL_REDIRECT",
                              "SESSION_COOKIE_HTTPONLY") and is_false(value):
                    cfg_rule("PR112", "warning", node.lineno,
                             f"`{name} = False` - cookies/redirects must be secure over HTTPS in production.")
                elif name == "REST_FRAMEWORK":
                    self.uses_drf = True
                    self.drf_location = (path, node.lineno)
                    for k, v in dict_keys(value).items():
                        self.drf_keys[k] = (path, v)
                elif name == "PASSWORD_HASHERS":
                    first = next((const_str(e) for e in getattr(value, "elts", []) if const_str(e)), "")
                    if any(w in first for w in WEAK_HASHERS):
                        self.add("PR115", "error", path, node.lineno,
                                 f"first password hasher is `{first}`; new passwords are stored with a fast, "
                                 f"crackable hash. Put Argon2 or PBKDF2 first.")
                elif name == "SIMPLE_JWT":
                    life = dict_keys(value).get("ACCESS_TOKEN_LIFETIME")
                    if life is not None and self.long_lifetime(life):
                        self.add("PR116", "warning", path, node.lineno,
                                 f"access token lives `{dotted(life)}`; a stolen token stays valid that long. "
                                 f"Keep access tokens short (5-60 min) and rotate refresh tokens.")
                elif name == "DATABASES":
                    self.databases_seen = True
                    if any(isinstance(n, ast.Constant) and isinstance(n.value, str) and "sqlite3" in n.value
                           for n in ast.walk(value)):
                        if conditional(node):
                            self.add("PR203", "info", path, node.lineno,
                                     "SQLite is configured behind a condition; make sure the production "
                                     "environment takes the PostgreSQL branch.")
                        else:
                            cfg_rule("PR203", "error", node.lineno,
                                     "SQLite allows one writer at a time - it cannot serve thousands of "
                                     "concurrent users. Use PostgreSQL in production (DATABASE_URL from the "
                                     "environment).")
                elif name == "ATOMIC_REQUESTS" and is_true(value):
                    cfg_rule("PR211", "warning", node.lineno,
                             "`ATOMIC_REQUESTS = True` holds a transaction (and its locks) for the whole "
                             "request. Transactions belong in the service, around the business step only.")
                elif name == "CACHES":
                    backends = [n.value for n in ast.walk(value) if isinstance(n, ast.Constant)
                                and isinstance(n.value, str) and "cache" in n.value.lower() and "." in n.value]
                    if backends and all(any(b in s for b in ("LocMem", "Dummy", "FileBased")) for s in backends):
                        cfg_rule("PR205", "warning", node.lineno,
                                 f"cache backend `{backends[0].rsplit('.', 1)[-1]}` lives inside one process; "
                                 f"with several workers/servers each has its own copy. Use Redis.")

    @staticmethod
    def env_default_truthy(call: ast.Call) -> bool:
        vals = [kw.value for kw in call.keywords if kw.arg == "default"] + list(call.args[1:2])
        return any(is_true(v) or (const_str(v) or "").lower() in ("true", "1", "yes", "on") for v in vals)

    @staticmethod
    def long_lifetime(node) -> bool:
        if not isinstance(node, ast.Call) or call_name(node) != "timedelta":
            return False
        limits = {"days": 1, "weeks": 1, "hours": 12, "minutes": 720, "seconds": 43200}
        for kw in node.keywords:
            if kw.arg in limits and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, (int, float)):
                if kw.value.value >= limits[kw.arg] and not (kw.arg == "hours" and kw.value.value == 12):
                    return True
        if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, (int, float)):
            return node.args[0].value >= 1         # timedelta(1) = one day
        return False

    # ---- code ------------------------------------------------------------- #
    def check_code(self, path: Path, tree, dirs, stem):
        imports = list(_MM.imports_of(tree, list(dirs)))
        http = (stem in self.http_names or any(d in self.http_names for d in dirs)
                or (stem not in NOT_HTTP_STEMS and not is_service_name(stem)
                    and any(matches(d, n, HTTP_IMPORTS) for _, d, n, _ in imports)))
        background = stem in BACKGROUND_STEMS or any(d in BACKGROUND_DIRS for d in dirs) \
            or stem.startswith(("seed", "populate", "load_"))
        models_file = stem == "models" or "models" in dirs
        settings = self.is_settings(path)
        demo = any(d in ("demo", "demos", "seed", "seeds", "fixtures", "examples") for d in dirs)             or stem.startswith(("seed", "demo", "populate"))
        dev = (settings and self.is_dev_settings(path)) or demo
        background = background or demo
        public_funcs = {local for _, d, n, local in imports
                        if n and (d.endswith(".public") or ".public." in d or d == "public")
                        and n[:1].islower()}
        if any(d == "rest_framework" or d.startswith("rest_framework.") for _, d, _, _ in imports):
            self.uses_drf = True
        if any("ratelimit" in d or "throttl" in d for _, d, _, _ in imports):
            self.throttle_in_code = True

        parents = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
        funcs = (ast.FunctionDef, ast.AsyncFunctionDef)
        seen = set()

        def once(rule, line):
            if (rule, line) in seen:
                return False
            seen.add((rule, line))
            return True

        def enclosing(node, types):
            while node in parents:
                node = parents[node]
                if isinstance(node, types):
                    return node
            return None

        def in_loop_body(node):
            """True when `node` runs once per iteration (loop body, comprehension element/filter)."""
            prev, cur, via_iter = node, parents.get(node), False
            while cur is not None:
                if isinstance(cur, (ast.For, ast.AsyncFor, ast.While)) and prev in cur.body:
                    return True
                if isinstance(cur, ast.comprehension):
                    via_iter = prev is cur.iter
                elif isinstance(cur, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
                    if not (via_iter and prev is cur.generators[0]):
                        return True       # element, filter, or an inner generator's iterable
                    via_iter = False      # the first iterable is evaluated once
                if isinstance(cur, funcs + (ast.ClassDef, ast.Lambda)):
                    return False
                prev, cur = cur, parents.get(cur)
            return False

        for node in ast.walk(tree):
            # ---- secrets ---------------------------------------------------- #
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
                s = const_str(node.value)
                for name in target_names(node):
                    if s and len(s) >= 8 and " " not in s and SECRET_NAME_RE.search(name) \
                            and not NOT_SECRET_NAME_RE.search(name):
                        self.add("PR102", "warning" if dev else "error", path, node.lineno,
                                 f"`{name}` is written in the source; anyone with the repository has it. "
                                 f"Read it from the environment / a secret store and rotate this value.")
                    if name in ("throttle_classes", "throttle_scope"):
                        self.throttle_in_code = True
                    if name == "pagination_class" and isinstance(node.value, ast.Constant) and node.value.value is None:
                        self.add("PR201", "warning", path, node.lineno,
                                 "`pagination_class = None`: the endpoint returns the whole table in one "
                                 "response. Page it, or accept it in prodcheck.json if the list is bounded.")
            if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                    and node.value.startswith("django-insecure-") and len(node.value) > 30                     and once("PR102", node.lineno):
                self.add("PR102", "warning" if dev else "error", path, node.lineno,
                         "a `django-insecure-` key is in the source; generate a new SECRET_KEY and read it "
                         "from the environment.")
            if isinstance(node, (ast.Name, ast.Attribute)) and \
                    (getattr(node, "id", None) or getattr(node, "attr", None)) == "csrf_exempt" \
                    and once("PR109", node.lineno):
                self.add("PR109", "warning", path, node.lineno,
                         "`csrf_exempt` turns off CSRF protection; fine only for token-authenticated or "
                         "signed (webhook) endpoints - say which.")
            if not isinstance(node, ast.Call):
                if isinstance(node, ast.ClassDef):
                    self.check_class(path, node, http)
                continue

            # ---- calls ------------------------------------------------------ #
            fname = call_name(node)
            owner = dotted(node.func.value) if isinstance(node.func, ast.Attribute) else ""
            kws = {kw.arg: kw.value for kw in node.keywords if kw.arg}

            # env default secret: os.environ.get("SECRET_KEY", "x"), env("API_KEY", default="x")
            if fname in ("get", "getenv", "env", "config", "str") and node.args:
                var = const_str(node.args[0]) or ""
                default = kws.get("default", node.args[1] if len(node.args) > 1 else None)
                d = const_str(default) if default is not None else None
                if var and SECRET_NAME_RE.search(var) and not NOT_SECRET_NAME_RE.search(var) \
                        and d and len(d) >= 8 and once("PR102", node.lineno):
                    self.add("PR102", "warning", path, node.lineno,
                             f"`{var}` falls back to a literal default; if the variable is missing on the "
                             f"server the known value is used. Fail loudly instead (no default).")
            if fname in ("execute", "executemany", "raw", "RawSQL", "extra") and node.args \
                    and builds_string(node.args[0]):
                self.add("PR105", "error", path, node.lineno,
                         f"SQL for `.{fname}()` is built by string formatting - SQL injection. Pass the "
                         f"values as parameters (`%s` placeholders + params list).")
            if (isinstance(node.func, ast.Name) and fname in ("eval", "exec")) \
                    or (owner, fname) in DANGEROUS_ATTR_CALLS \
                    or (owner == "yaml" and fname == "load" and "Safe" not in dotted(kws.get("Loader", ast.Constant(""))))\
                    or (owner == "subprocess" and is_true(kws.get("shell"))):
                self.add("PR110", "error", path, node.lineno,
                         f"`{dotted(node.func)}()` can execute attacker-controlled code if its input ever comes "
                         f"from a request. Use a safe alternative (json, yaml.safe_load, argument lists).")
            if is_false(kws.get("verify")):
                self.add("PR111", "warning", path, node.lineno,
                         "`verify=False` disables TLS checks: anyone on the network can read and change the "
                         "traffic. Fix the CA bundle instead.")
            if fname == "mark_safe" and node.args and const_str(node.args[0]) is None:
                self.add("PR114", "warning", path, node.lineno,
                         "`mark_safe()` on built content - if any part comes from a user this is XSS. "
                         "Use format_html().")
            if fname == "permission_classes" and any("AllowAny" in dotted(a) for a in node.args):
                fn = enclosing(node, funcs)
                if fn and not PUBLIC_NAME_RE.search(fn.name):
                    self.add("PR106", "warning", path, node.lineno,
                             f"`{fn.name}` allows anonymous access. If it is truly public, accept it in "
                             f"prodcheck.json with a reason; otherwise require authentication.")
            # ---- performance ---------------------------------------------- #
            in_loop = in_loop_body(node)
            loop_fn = enclosing(node, funcs) if in_loop else None   # one N+1 finding per function
            if in_loop and not background and ("PR202", getattr(loop_fn, "lineno", -1)) not in seen:
                chain = [n.attr for n in ast.walk(node.func) if isinstance(n, ast.Attribute)]
                orm = "objects" in chain and "select_for_update" not in chain   # per-row lock is deliberate
                single = isinstance(node.func, ast.Name) and fname in public_funcs and not fname.endswith(
                    ("_by_ids", "_many", "_bulk", "_batch"))
                if orm or single:
                    seen.add(("PR202", getattr(loop_fn, "lineno", -1)))
                if orm:
                    self.add("PR202", "warning", path, node.lineno,
                             f"`{dotted(node.func)}()` runs once per loop iteration (N+1). Fetch everything "
                             f"in one query before the loop (`filter(id__in=...)`, `bulk_create`, "
                             f"`select_related` inside the module).")
                elif single:
                    self.add("PR202", "warning", path, node.lineno,
                             f"public API `{fname}()` called inside a loop - one call (and query) per row. "
                             f"Add a batch function (`{fname}s_by_ids(ids)`) to the owning module.")
            client = owner.split(".")[-1] if owner else ""
            if client in HTTP_CLIENTS and fname in HTTP_VERBS:
                if "timeout" not in kws:
                    self.add("PR207", "warning", path, node.lineno,
                             f"`{owner}.{fname}()` without `timeout=`: a slow provider holds a worker forever, "
                             f"and under load all workers end up waiting. Set a timeout (e.g. 5s).")
                if not background:
                    self.add("PR206", "warning", path, node.lineno,
                             f"outbound HTTP (`{owner}.{fname}`) inside request code; the user waits for the "
                             f"provider. Move it to a background task (Celery/RQ) unless the answer is "
                             f"needed now.")
            elif fname in MAIL_CALLS and not background:
                self.add("PR206", "warning", path, node.lineno,
                         f"`{fname}()` sends mail inside the request (100ms-seconds per message). Queue it "
                         f"as a background task.")
            if owner == "time" and fname == "sleep" and not background:
                self.add("PR208", "warning", path, node.lineno,
                         "`time.sleep()` in application code blocks a worker for the whole pause.")
            if models_file and fname in ID_FIELD_TYPES:
                fieldname = self.assigned_name(node, parents)
                # audit columns (created_by_user_id ...) are written, rarely searched: not flagged
                if fieldname and fieldname.endswith("_id") and "_by_" not in fieldname and not any(
                        is_true(kws.get(k)) for k in ("db_index", "unique", "primary_key")):
                    cls = enclosing(node, (ast.ClassDef,))
                    if cls is not None and not self.indexed_in_meta(cls, fieldname):
                        self.unindexed[(path, cls.lineno, cls.name)].append(fieldname)
            if http and node.keywords and is_true(kws.get("many")):
                fn = enclosing(node, funcs)
                in_decorator = fn is not None and any(node is n for d in fn.decorator_list for n in ast.walk(d))
                if fn and not in_decorator and not any(
                        "paginat" in dotted(n).lower() or "page" == getattr(n, "id", "")
                        for s in fn.body for n in ast.walk(s)) and once("PR201", fn.lineno):
                    self.list_views.append((path, fn.lineno, fn.name, False))

    @staticmethod
    def assigned_name(node, parents):
        p = parents.get(node)
        if isinstance(p, ast.Assign):
            names = target_names(p)
            return names[0] if names else None
        if isinstance(p, ast.AnnAssign):
            names = target_names(p)
            return names[0] if names else None
        return None

    @staticmethod
    def indexed_in_meta(cls: ast.ClassDef, field: str) -> bool:
        for n in cls.body:
            if isinstance(n, ast.ClassDef) and n.name == "Meta":
                return any(const_str(c) == field for c in ast.walk(n))
        return False

    def check_class(self, path: Path, cls: ast.ClassDef, http: bool):
        bases = {b.attr if isinstance(b, ast.Attribute) else getattr(b, "id", "") for b in cls.bases}
        attrs = {t: n.value for n in cls.body if isinstance(n, ast.Assign) for t in target_names(n)}
        # serializer Meta.fields = "__all__"
        if any("Serializer" in b for b in bases):
            for n in cls.body:
                if isinstance(n, ast.ClassDef) and n.name == "Meta":
                    for s in n.body:
                        if isinstance(s, ast.Assign) and "fields" in target_names(s) and const_str(s.value) == "__all__":
                            self.add("PR113", "warning", path, s.lineno,
                                     f"`{cls.name}` uses `fields = \"__all__\"`: every new column (password "
                                     f"hash, internal flags) is exposed and writable automatically. List the "
                                     f"fields.")
        perm = attrs.get("permission_classes")
        if perm is not None and "AllowAny" in dotted(perm) and not PUBLIC_NAME_RE.search(cls.name):
            self.add("PR106", "warning", path, cls.lineno,
                     f"`{cls.name}` allows anonymous access. If it is truly public, accept it in "
                     f"prodcheck.json with a reason; otherwise require authentication.")
        if bases & LIST_BASES and "pagination_class" not in attrs:
            self.list_views.append((path, cls.lineno, cls.name, True))

    # ---- project-level ---------------------------------------------------- #
    def check_project(self):
        where = self.drf_location[0] if self.drf_location else (self.settings_files[0] if self.settings_files
                                                                 else self.root)
        line = self.drf_location[1] if self.drf_location else 0
        if self.uses_drf:
            perm = self.drf_keys.get("DEFAULT_PERMISSION_CLASSES")
            if perm is None or "AllowAny" in dotted(perm[1]):
                self.add("PR107", "error", where, line,
                         "DRF's default permission is AllowAny, so every endpoint that forgets "
                         "`permission_classes` is open to anonymous users. Set REST_FRAMEWORK"
                         "['DEFAULT_PERMISSION_CLASSES'] to IsAuthenticated and open public endpoints "
                         "explicitly.")
            if "DEFAULT_THROTTLE_CLASSES" not in self.drf_keys and not self.throttle_in_code:
                self.add("PR108", "warning", where, line,
                         "no rate limiting anywhere: login can be brute-forced and one client can exhaust "
                         "the workers. Set DEFAULT_THROTTLE_CLASSES/RATES (anon + user) and a stricter "
                         "scope on login/OTP.")
            global_pagination = "DEFAULT_PAGINATION_CLASS" in self.drf_keys
            per_file = defaultdict(list)          # one finding per file, naming every endpoint
            for path, ln, name, generic in self.list_views:
                if not (generic and global_pagination):   # generic list views inherit the global paginator
                    per_file[path].append((ln, name))
            for path, items in per_file.items():
                names = ", ".join(f"`{n}` (line {ln})" for ln, n in items)
                self.add("PR201", "warning", path, items[0][0],
                         f"{len(items)} endpoint(s) return a list without pagination: {names}"
                         + (". The global DEFAULT_PAGINATION_CLASS does not apply to APIView/function views - "
                            "call the paginator explicitly"
                            if global_pagination else ". REST_FRAMEWORK has no DEFAULT_PAGINATION_CLASS")
                         + ". At scale one request can load a whole table; bounded lists can be accepted "
                           "in prodcheck.json.")
        for (path, ln, cls), fields in self.unindexed.items():
            self.add("PR209", "warning", path, ln,
                     f"`{cls}` stores other entities' ids without an index: {', '.join(fields)}. Every "
                     f"lookup or filter by them scans the table. Add `db_index=True` (or a Meta index).")
        prod = self.prod_settings_text
        if self.settings_files and prod:
            uses_db = "DATABASES" in prod or "dj_database_url" in prod or "DATABASE_URL" in prod
            if uses_db and "sqlite3" not in prod and not re.search(r"CONN_MAX_AGE|conn_max_age", prod):
                self.add("PR204", "warning", where, 0,
                         "database connections are opened and closed on every request. Set CONN_MAX_AGE "
                         "(e.g. 60) with CONN_HEALTH_CHECKS, and put PgBouncer in front of PostgreSQL "
                         "when workers x servers approaches max_connections.")
            if "CACHES" not in prod:
                self.add("PR205", "warning", where, 0,
                         "no CACHES setting: Django falls back to a per-process memory cache. Configure "
                         "Redis so all workers share one cache (and throttling counters).")
        self.check_dependencies()

    def check_dependencies(self):
        files = self.find_files(("requirements*.txt", "requirements/*.txt", "*/requirements*.txt",
                                 "pyproject.toml", "Pipfile", "setup.cfg", "Dockerfile", "*/Dockerfile",
                                 "Procfile", "docker-compose*.yml", "compose*.yml"))
        if not files:
            self.notes.append("no requirements/pyproject/Dockerfile found - could not check for a production "
                              "application server (PR210)")
            return
        text = "\n".join(p.read_text(encoding="utf-8-sig", errors="replace").lower() for p in files)
        if not any(s in text for s in SERVER_PACKAGES):
            self.add("PR210", "warning", files[0], 0,
                     "no production server (gunicorn / uvicorn / daphne ...) in the dependencies. "
                     "`runserver` is single-process and not built for load or for exposure to the internet.")

    # ---- scoring ---------------------------------------------------------- #
    def score(self):
        lost = defaultdict(int)
        for f in self.findings:
            if f.severity in ("error", "warning"):
                lost[f.category] += WEIGHTS[f.category][f.severity]
        table = {}
        for key, (title, budget) in CATEGORIES.items():
            table[key] = {"title": title, "max": budget, "score": max(0, budget - lost[key]),
                          "errors": sum(f.category == key and f.severity == "error" for f in self.findings),
                          "warnings": sum(f.category == key and f.severity == "warning" for f in self.findings)}
        total = sum(v["score"] for v in table.values())
        gates = [f"{CATEGORIES[c][0]}: {table[c]['errors']} error(s)"
                 for c in HARD_GATE_CATEGORIES if table[c]["errors"]]
        return table, total, gates


def render_text(ch: Checker, table, total, gates, min_score, passed, weakened) -> str:
    out = []
    w = out.append
    w("PRODUCTION READINESS CHECK (security + performance)")
    w(f"project       : {ch.root}")
    w(f"settings files: {', '.join(ch.rel(p) + (' [dev]' if ch.is_dev_settings(p) else '') for p in ch.settings_files) or 'none found'}")
    w(f"uses DRF      : {'yes' if ch.uses_drf else 'no'}")
    if weakened:
        w(f"!! WEAKENED: {', '.join(weakened)} - say so when reporting the score")
    w("")
    order = {"error": 0, "warning": 1, "accepted": 2, "info": 3}
    for key, (title, _) in CATEGORIES.items():
        items = sorted((f for f in ch.findings if f.category == key), key=lambda f: (order[f.severity], f.file, f.line))
        if not items:
            continue
        w(title.upper())
        for f in items:
            w(f"  [{f.severity:<8}] {f.rule} {f.file}:{f.line}" if f.line else f"  [{f.severity:<8}] {f.rule} {f.file}")
            w(f"             {f.message}")
            if f.reason:
                w(f"             accepted because: {f.reason}")
        w("")
    for note in ch.notes:
        w(f"note: {note}")
    w("STATIC SCORE (a ceiling - judgement and the load test can only lower it)")
    for row in table.values():
        w(f"  {row['title']:<22} {row['score']:>3} / {row['max']:<3}  ({row['errors']} errors, {row['warnings']} warnings)")
    w(f"  {'TOTAL':<22} {total:>3} / 100   (minimum {min_score})")
    for g in gates:
        w(f"  HARD GATE BROKEN - {g}")
    w("")
    w("RESULT: " + ("PASS" if passed else "FAIL"))
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Check security and performance readiness of a Python backend.")
    ap.add_argument("root", help="project root")
    ap.add_argument("--config", help="path to prodcheck.json (default: <root>/prodcheck.json if present)")
    ap.add_argument("--min-score", type=int, help="minimum total to pass (default 90)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    cfg = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULTS.items()}
    cfg_path = Path(args.config) if args.config else root / "prodcheck.json"
    if cfg_path.is_file():
        try:
            user_cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as exc:
            print(f"error: {cfg_path} is not valid JSON: {exc}", file=sys.stderr)
            return 2
        unknown = set(user_cfg) - set(DEFAULTS)
        if unknown:
            print(f"error: unknown keys in {cfg_path.name}: {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
        cfg.update(user_cfg)
    elif args.config:
        print(f"error: config {cfg_path} not found", file=sys.stderr)
        return 2
    if args.min_score is not None:
        cfg["min_score"] = args.min_score
    weakened = [k for k in ("min_score",) if cfg[k] < DEFAULTS[k]]
    if set(cfg["dev_settings"]) - set(DEFAULTS["dev_settings"]):
        weakened.append("dev_settings (extra names treated as development)")

    ch = Checker(root, cfg).run()
    table, total, gates = ch.score()
    passed = total >= cfg["min_score"] and not gates
    if args.json:
        print(json.dumps({
            "passed": passed, "total": total, "min_score": cfg["min_score"], "hard_gates_broken": gates,
            "categories": table, "config_weakened": weakened,
            "settings_files": [ch.rel(p) for p in ch.settings_files], "uses_drf": ch.uses_drf,
            "findings": [f.as_dict() for f in ch.findings], "notes": ch.notes,
        }, indent=2, ensure_ascii=False))
    else:
        print(render_text(ch, table, total, gates, cfg["min_score"], passed, weakened))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
