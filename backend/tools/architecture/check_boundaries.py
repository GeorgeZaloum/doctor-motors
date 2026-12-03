#!/usr/bin/env python3
"""Modular-monolith boundary checker for Python backends (Django, DRF, FastAPI).

Standard library only. Reads the source tree with `ast`; never imports or runs
the project, so it is safe on any codebase and needs no virtualenv.

    python check_boundaries.py <project_root> [--json] [--min-score 90]
                               [--modules-root apps] [--config modmono.json]
                               [--write-baseline FILE] [--baseline FILE]

Exit code: 0 = pass, 1 = fail (score below the minimum or a hard gate broken),
2 = could not analyse (no modules found, bad config).

Legacy codebases: `--write-baseline arch-baseline.json` records today's findings;
later runs with `--baseline arch-baseline.json` pass as long as nothing NEW was
added (a ratchet), while still printing the honest absolute score.

The score is a CEILING, not a verdict: the script only sees what is statically
visible (imports, relation fields, ORM calls in the HTTP layer...). Whether the
boundaries are the right ones, or the services are well designed, is a human /
model judgement that can only lower the number.

Regression tests live in ../tests/test_check_boundaries.py - run them after any change.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

# --------------------------------------------------------------------------- #
# Defaults (all overridable from modmono.json)
# --------------------------------------------------------------------------- #
DEFAULTS = {
    "modules_root": None,          # e.g. "apps"; auto-detected when null
    "import_prefix": None,         # e.g. "apps"; derived from modules_root when null
    "public": ["public", "contracts", "facade"],
    "shared": ["shared", "common", "core", "kernel", "utils", "lib"],
    "data_layers": ["models", "repositories", "selectors", "managers",
                    "querysets", "migrations", "orm", "tables", "entities"],
    "http_files": ["views", "viewsets", "routers", "router", "endpoints",
                   "controllers", "routes"],
    "auth_user_module": None,      # module that owns AUTH_USER_MODEL; auto-detected
    "max_handler_statements": 12,
    "max_handler_branches": 4,
    "max_service_statements": 60,
    "max_service_methods": 15,
    "chatty_files": 8,
    "allow": [],                   # [{"from": "orders", "to": "accounts", "rules": ["MM202"], "reason": "..."}]
    "min_score": 90,
}
# thresholds whose loosening makes the check easier to pass: key -> direction that weakens
WEAKENING = {"min_score": "lower", "max_handler_statements": "higher", "max_handler_branches": "higher",
             "max_service_statements": "higher", "max_service_methods": "higher", "chatty_files": "higher"}

SKIP_DIRS = {"venv", ".venv", "env", ".env", "node_modules", "__pycache__", ".git",
             "site-packages", "staticfiles", "static", "media", "build", "dist",
             ".tox", ".mypy_cache", ".pytest_cache", "htmlcov"}

CATEGORIES = {
    "domain": ("Strict domain boundaries", 30),
    "database": ("Database autonomy", 25),
    "service": ("Service layer & SOLID", 25),
    "communication": ("In-memory communication", 20),
}
WEIGHTS = {
    "domain": {"error": 8, "warning": 2},
    "database": {"error": 9, "warning": 3},
    "service": {"error": 5, "warning": 2},
    "communication": {"error": 7, "warning": 2},
}
CYCLE_PENALTY = 12
HARD_GATE_CATEGORIES = ("domain", "database")

RULES = {
    "MM101": ("domain", "Cross-module import of internals"),
    "MM102": ("domain", "Dynamic import of another module's internals"),
    "MM103": ("domain", "Dependency cycle between modules"),
    "MM104": ("domain", "Shared kernel depends on a module"),
    "MM105": ("domain", "Code outside any module reaches into a module's internals"),
    "MM106": ("domain", "Chatty module pair"),
    "MM107": ("domain", "Test or management command reaches into another module's internals"),
    "MM108": ("domain", "One module holds most of the code"),
    "MM201": ("database", "Cross-module import of the data layer"),
    "MM202": ("database", "Relation field pointing at another module's model"),
    "MM203": ("database", "Migration history depends on another module"),
    "MM204": ("database", "Raw SQL touching another module's table"),
    "MM205": ("database", "Dynamic lookup of another module's model"),
    "MM206": ("database", "Table name hides which module owns it"),
    "MM207": ("database", "Shared kernel owns a table"),
    "MM208": ("database", "Signal receiver bound to another module's model"),
    "MM209": ("database", "Generic relation can point into any module's table"),
    "MM301": ("service", "ORM access in the HTTP layer"),
    "MM302": ("service", "HTTP layer imports the data layer directly"),
    "MM303": ("service", "Fat HTTP handler"),
    "MM304": ("service", "Service layer coupled to the web framework"),
    "MM305": ("service", "Module has an HTTP layer but no service layer"),
    "MM306": ("service", "Persistence logic inside a serializer"),
    "MM307": ("service", "ORM access in a service that has a repository/selector layer"),
    "MM308": ("service", "Transaction managed in the HTTP layer"),
    "MM309": ("service", "Object saved or deleted from the HTTP layer"),
    "MM310": ("service", "Generic write view persists without a service"),
    "MM311": ("service", "Oversized service"),
    "MM312": ("service", "Override breaks the base signature (Liskov)"),
    "MM313": ("service", "Override refuses inherited behaviour (Liskov)"),
    "MM314": ("service", "Service branches on a concrete subtype (Liskov)"),
    "MM401": ("communication", "Module is used by others but exposes no public API"),
    "MM402": ("communication", "HTTP used for in-process communication"),
    "MM403": ("communication", "Public API leaks ORM models"),
    "MM404": ("communication", "Public function without type hints"),
    "MM405": ("communication", "Query written inside the public package"),
}

RELATION_FIELDS = {"ForeignKey", "OneToOneField", "ManyToManyField",
                   "ParentalKey", "TreeForeignKey", "TreeOneToOneField"}
GENERIC_RELATIONS = {"GenericForeignKey", "GenericRelation"}
WEB_HARD = ("rest_framework.response", "rest_framework.request", "rest_framework.views",
            "rest_framework.viewsets", "rest_framework.decorators", "rest_framework.generics",
            "django.http", "django.shortcuts", "fastapi", "starlette", "flask")
WEB_SOFT = ("rest_framework.exceptions", "rest_framework.serializers", "rest_framework.status")
# a file importing one of these handles HTTP, whatever it is called
HTTP_IMPORTS = ("rest_framework.views", "rest_framework.viewsets", "rest_framework.generics",
                "rest_framework.decorators", "rest_framework.mixins", "django.views", "django.http",
                "django.shortcuts", "ninja", "fastapi", "flask")
NOT_HTTP_STEMS = {"admin", "middleware", "urls", "apps", "exceptions", "permissions", "throttling",
                  "authentication", "renderers", "pagination", "filters", "signals", "tasks"}
TEST_CLIENTS = ("rest_framework.test", "django.test")
SERIALIZER_METHODS = ("create", "update", "save", "to_representation", "to_internal_value")
ORM_SHORTCUTS = {"get_object_or_404", "get_list_or_404"}
SQLA_SESSION_CALLS = {"execute", "scalars", "scalar", "scalar_one", "scalar_one_or_none",
                      "query", "commit", "flush", "add", "add_all"}
GENERIC_WRITE_VIEWS = {"ModelViewSet", "CreateAPIView", "ListCreateAPIView", "UpdateAPIView",
                       "DestroyAPIView", "RetrieveUpdateAPIView", "RetrieveDestroyAPIView",
                       "RetrieveUpdateDestroyAPIView", "CreateModelMixin", "UpdateModelMixin",
                       "DestroyModelMixin", "CreateView", "UpdateView", "DeleteView"}
WRITE_HOOKS = {"perform_create", "perform_update", "perform_destroy", "create", "update", "destroy",
               "partial_update", "post", "put", "patch", "delete", "form_valid"}
# what a composition root (config/, a root conftest ...) may import from a module besides its public API
WIRING = {"urls", "apps", "views", "viewsets", "routers", "router", "routing", "consumers",
          "tasks", "api", "admin", "handlers", "asgi", "wsgi", "celery", "signals"}
SQL_TABLE_RE = re.compile(r"\b(?:from|join|update|into|table)\s+[`\"\[]?([A-Za-z_][\w]*)", re.I)
LOCAL_URL_RE = re.compile(r"https?://(?:localhost|127\.0\.0\.1|0\.0\.0\.0)\b", re.I)
AUTH_USER_RE = re.compile(r"^\s*AUTH_USER_MODEL\s*=\s*['\"](\w+)\.\w+['\"]", re.M)
OUTSIDE = "(outside modules)"


class UsageError(Exception):
    pass


@dataclass
class Finding:
    rule: str
    severity: str            # error | warning | info | accepted
    file: str
    line: int
    message: str
    module: str = ""
    target: str = ""
    category: str = ""
    reason: str = ""

    def as_dict(self):
        return {k: v for k, v in self.__dict__.items() if v not in ("", None)}


@dataclass
class Module:
    name: str
    path: Path
    label: str
    has_public: bool = False
    has_services: bool = False
    has_http: bool = False
    has_repo_layer: bool = False
    n_files: int = 0


# --------------------------------------------------------------------------- #
# Discovery helpers
# --------------------------------------------------------------------------- #
def looks_like_module(path: Path) -> bool:
    if not path.is_dir() or path.name in SKIP_DIRS or path.name.startswith((".", "_")):
        return False
    markers = ("apps.py", "models.py", "services.py", "views.py", "models", "services",
               "public", "public.py", "api", "router.py", "routers")
    return any((path / m).exists() for m in markers)


def detect_modules_root(root: Path, shared: set) -> Path | None:
    for candidate in ("apps", "modules", "src/apps", "src/modules", "src", "app/modules", "backend/apps"):
        p = root / candidate
        if p.is_dir() and any(looks_like_module(c) for c in p.iterdir() if c.name not in shared):
            return p
    if any(looks_like_module(c) for c in root.iterdir() if c.name not in shared):
        return root
    return None


def read_app_label(module_path: Path) -> str | None:
    apps_py = module_path / "apps.py"
    if not apps_py.is_file():
        return None
    try:
        tree = ast.parse(apps_py.read_text(encoding="utf-8-sig", errors="replace"))
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            t = node.targets[0]
            if isinstance(t, ast.Name) and t.id == "label" and isinstance(node.value, ast.Constant) \
                    and isinstance(node.value.value, str):
                return node.value.value
    return None


def iter_py(path: Path, prune=()):
    """All .py files under path, never descending into virtualenvs, caches or `prune` dirs."""
    pruned = {Path(p).resolve() for p in prune}
    for dirpath, dirnames, filenames in os.walk(path):
        here = Path(dirpath)
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")
                             and (here / d).resolve() not in pruned)
        for name in sorted(filenames):
            if name.endswith(".py"):
                yield here / name


SERVICE_NAMES = {"services", "service", "use_cases", "usecases"}


def is_service_name(stem: str) -> bool:
    return stem in SERVICE_NAMES or stem.endswith(("_service", "_services", "_use_case"))


def call_name(node: ast.Call) -> str:
    f = node.func
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""


def matches(dotted: str, imported: str | None, prefixes) -> bool:
    full = f"{dotted}.{imported}" if imported else dotted
    return any(dotted == p or dotted.startswith(p + ".") or full == p or full.startswith(p + ".")
               for p in prefixes)


def count_statements(body) -> tuple[int, int]:
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    nodes = [n for stmt in body for n in ast.walk(stmt)]
    return (sum(isinstance(n, ast.stmt) for n in nodes),
            sum(isinstance(n, (ast.If, ast.For, ast.While, ast.Try, ast.AsyncFor)) for n in nodes))


def signature_break(base, sub) -> str | None:
    """Why `sub` cannot stand in for `base` at a call site, or None (Liskov, MM312)."""
    b, s = base.args, sub.args
    if s.vararg and s.kwarg:
        return None                          # accepts anything the base accepts
    static = any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in base.decorator_list)
    b_all = [a.arg for a in b.posonlyargs + b.args]
    s_all = [a.arg for a in s.posonlyargs + s.args]
    b_pos, s_pos = (b_all, s_all) if static else (b_all[1:], s_all[1:])
    b_optional = set(b_pos[len(b_pos) - len(b.defaults):]) if b.defaults else set()
    s_required = set(s_pos[:len(s_pos) - len(s.defaults)]) if s.defaults else set(s_pos)
    if len(s_pos) < len(b_pos) and not s.vararg:
        return f"drops parameter(s) {', '.join(b_pos[len(s_pos):])} that the base accepts"
    for i, name in enumerate(b_pos):
        if i < len(s_pos) and s_pos[i] != name and not s.kwarg:
            return f"renames parameter `{name}` to `{s_pos[i]}` (keyword callers break)"
    extra = [n for n in s_pos[len(b_pos):] if n in s_required]
    if extra:
        return f"adds required parameter(s) {', '.join(extra)} the base does not have"
    made_required = sorted(b_optional & s_required)
    if made_required:
        return f"makes optional parameter(s) {', '.join(made_required)} required"
    s_kw = {a.arg for a in s.kwonlyargs}
    s_kw_required = {a.arg for a, d in zip(s.kwonlyargs, s.kw_defaults) if d is None}
    b_kw = {a.arg for a in b.kwonlyargs}
    b_kw_optional = {a.arg for a, d in zip(b.kwonlyargs, b.kw_defaults) if d is not None}
    if not s.kwarg:
        lost = sorted(n for n in b_kw if n not in s_kw and n not in s_pos)
        if lost:
            return f"no longer accepts keyword(s) {', '.join(lost)}"
    new_required = sorted((s_kw_required - b_kw) | (s_kw_required & b_kw_optional))
    if new_required:
        return f"requires keyword(s) {', '.join(new_required)} that callers of the base do not pass"
    if base.returns is not None and sub.returns is not None and ast.unparse(sub.returns) == "None" \
            and ast.unparse(base.returns) != "None":
        return f"returns None where the base promises `{ast.unparse(base.returns)}`"
    return None


# --------------------------------------------------------------------------- #
# Analyzer
# --------------------------------------------------------------------------- #
class Analyzer:
    def __init__(self, root: Path, cfg: dict):
        self.root = root
        self.cfg = cfg
        self.public = set(cfg["public"])
        self.shared_names = set(cfg["shared"])
        self.data_layers = set(cfg["data_layers"])
        self.http_names = set(cfg["http_files"])
        self.findings: list[Finding] = []
        self.notes: list[str] = []
        self.modules: dict[str, Module] = {}
        self.by_label: dict[str, str] = {}
        # deps[a][b] = {"public": set(files), "internal": set(files)}
        self.deps = defaultdict(lambda: defaultdict(lambda: {"public": set(), "internal": set()}))
        # internal_heads[target module][first path segment] = number of import sites
        self.internal_heads = defaultdict(lambda: defaultdict(int))

        mroot = cfg["modules_root"]
        self.modules_root = (root / mroot) if mroot else detect_modules_root(root, self.shared_names)
        if self.modules_root is None or not self.modules_root.is_dir():
            raise UsageError("No modules found. Pass --modules-root <dir> (the folder that "
                             "contains one package per module).")
        prefix = cfg["import_prefix"]
        if prefix is None:
            rel = self.modules_root.relative_to(root).parts
            # a leading "src" is normally on sys.path rather than part of the import name
            prefix = ".".join(p for i, p in enumerate(rel) if not (i == 0 and p == "src"))
        self.prefix = [p for p in prefix.split(".") if p]

        for child in sorted(self.modules_root.iterdir()):
            if child.name in self.shared_names or not looks_like_module(child):
                continue
            label = read_app_label(child) or child.name
            self.modules[child.name] = Module(child.name, child, label)
            self.by_label[label.lower()] = child.name
            self.by_label.setdefault(child.name.lower(), child.name)
        if not self.modules:
            raise UsageError(f"No module packages found under {self.modules_root}.")

        places = {root, self.modules_root, self.modules_root.parent}
        candidates = {d.resolve(): d for place in places for d in place.iterdir()
                      if d.is_dir() and d.name in self.shared_names}
        self.shared_dirs = list(candidates.values())
        self.user_module = cfg["auth_user_module"] or self._detect_user_module()

    # ---- helpers ---------------------------------------------------------- #
    def _detect_user_module(self) -> str | None:
        for p in iter_py(self.root):
            if "settings" not in p.stem and "settings" not in p.parts:
                continue
            m = AUTH_USER_RE.search(p.read_text(encoding="utf-8-sig", errors="replace"))
            if m:
                return self.by_label.get(m.group(1).lower())
        return None

    def rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def resolve(self, dotted: str):
        """dotted import path -> (module_name, inner_parts) or None."""
        parts = dotted.split(".")
        n = len(self.prefix)
        if n:
            for i in range(0, min(3, len(parts) - n + 1)):
                if parts[i:i + n] == self.prefix:
                    rest = parts[i + n:]
                    break
            else:
                return None
        else:
            rest = parts
        if rest and rest[0] in self.modules:
            return rest[0], rest[1:]
        return None

    def label_to_other(self, label: str, own: str) -> str | None:
        mod = self.by_label.get(label.lower())
        return mod if mod and mod != own else None

    def user_owner_if_foreign(self, node, own: str) -> str | None:
        text = ast.unparse(node)
        if ("AUTH_USER_MODEL" in text or "get_user_model" in text) \
                and self.user_module and self.user_module != own:
            return self.user_module
        return None

    def add(self, rule, severity, path, line, message, module="", target=""):
        category = RULES[rule][0]
        reason = ""
        if severity in ("error", "warning"):
            for entry in self.cfg["allow"]:
                if not str(entry.get("reason", "")).strip():
                    continue
                if entry.get("from") not in (module, "*"):
                    continue
                if target and entry.get("to") not in (target, "*"):
                    continue
                if not target and entry.get("to") not in (None, "*"):
                    continue
                if entry.get("rules") and rule not in entry["rules"]:
                    continue
                severity, reason = "accepted", entry["reason"]
                break
        self.findings.append(Finding(rule, severity, self.rel(path), line, message,
                                     module, target, category, reason))

    def parse(self, path: Path):
        try:
            return ast.parse(path.read_text(encoding="utf-8-sig", errors="replace"), filename=str(path))
        except SyntaxError as exc:
            self.notes.append(f"could not parse {self.rel(path)}: {exc.msg} (line {exc.lineno})")
            return None

    @staticmethod
    def imports_of(tree, pkg_parts):
        """Yield (node, dotted_base, imported_name | None, local_name) for every import."""
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    yield node, a.name, None, (a.asname or a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    up = node.level - 1
                    base = list(pkg_parts[:len(pkg_parts) - up] if up else pkg_parts)
                    if node.module:
                        base += node.module.split(".")
                    dotted = ".".join(base)
                else:
                    dotted = node.module or ""
                for a in node.names:
                    yield node, dotted, a.name, (a.asname or a.name)

    def target_of(self, dotted, imported):
        """-> (module, inner_parts_including_imported_name, head) or None."""
        hit = self.resolve(dotted) if dotted else None
        if hit:
            tmod, inner = hit
            full = list(inner) + ([imported] if imported and imported != "*" else [])
            return tmod, full, (full[0] if full else None)
        if imported and dotted:
            hit = self.resolve(f"{dotted}.{imported}")
            if hit:                         # `from apps import orders` -> the module root itself
                return hit[0], list(hit[1]), (hit[1][0] if hit[1] else None)
        return None

    # ---- file classification ---------------------------------------------- #
    @staticmethod
    def is_test(dirs, stem) -> bool:
        return (any(p in ("tests", "test", "testing", "factories", "fixtures", "management") for p in dirs)
                or stem.startswith("test_") or stem.endswith("_test")
                or stem in ("tests", "conftest", "factories"))

    def classify(self, rel_parts: tuple) -> dict:
        stem = Path(rel_parts[-1]).stem
        dirs = rel_parts[:-1]
        first = dirs[0] if dirs else stem
        return {
            "test": self.is_test(dirs, stem),
            "migration": "migrations" in dirs,
            "public": first in self.public,
            "http": stem in self.http_names or any(d in self.http_names for d in dirs),
            "serializer": stem.startswith("serializer") or "serializers" in dirs,
            "service": is_service_name(stem) or any(d in SERVICE_NAMES for d in dirs),
            "init": stem == "__init__",
            "stem": stem,
            "dirs": dirs,
        }

    # ---- passes ----------------------------------------------------------- #
    def run(self):
        for mod in self.modules.values():
            for p in mod.path.iterdir():
                stem = p.stem if p.is_file() else p.name
                if stem in self.public:
                    mod.has_public = True
                if is_service_name(stem):
                    mod.has_services = True
                if stem in ("repositories", "selectors"):
                    mod.has_repo_layer = True
            for path in iter_py(mod.path):
                self.check_module_file(mod, path)
        for d in self.shared_dirs:
            for path in iter_py(d):
                self.check_shared_file(path)
        owned = [m.path for m in self.modules.values()] + self.shared_dirs
        for path in iter_py(self.root, prune=owned):
            self.check_outside_file(path)
        self.check_modules()
        self.check_liskov()
        self.check_cycles()
        return self

    def check_module_file(self, mod: Module, path: Path):
        rel_parts = path.relative_to(mod.path).parts
        kind = self.classify(rel_parts)
        tree = self.parse(path)
        if tree is None:
            return
        pkg_parts = self.prefix + [mod.name] + list(rel_parts[:-1])
        imports = list(self.imports_of(tree, pkg_parts))

        plain = not (kind["test"] or kind["migration"])
        if plain and not (kind["http"] or kind["service"] or kind["public"] or kind["serializer"]) \
                and kind["stem"] not in NOT_HTTP_STEMS and "admin" not in kind["dirs"] \
                and any(matches(d, n, HTTP_IMPORTS) for _, d, n, _ in imports):
            kind["http"] = True           # a view by content, whatever the file is called
        kind["sqlalchemy"] = any(d == "sqlalchemy" or d.startswith("sqlalchemy.") for _, d, _, _ in imports)
        if plain:
            mod.has_http |= kind["http"]
            mod.has_services |= kind["service"]
            mod.n_files += not kind["init"]

        names: dict[str, tuple] = {}          # local name -> (module, inner parts)
        own_model_names: set[str] = set()
        for node, dotted, imported, local in imports:
            target = self.target_of(dotted, imported)
            if target is None:
                self.check_framework_import(mod, path, kind, node, dotted, imported)
                continue
            tmod, inner, head = target
            names[local] = (tmod, inner)
            if tmod == mod.name:
                self.check_own_import(mod, path, kind, node, head, local, own_model_names)
            else:
                self.cross_module_import(mod, path, kind, node.lineno, tmod, inner, head, "MM101")
        if not kind["test"]:
            self.check_ast(mod, path, kind, tree, names, own_model_names)

    def cross_module_import(self, mod, path, kind, line, tmod, inner, head, internal_rule):
        is_public = head in self.public
        shown = ".".join(self.prefix + [tmod] + inner)
        if kind["test"]:
            if not is_public:
                self.add("MM107", "warning", path, line,
                         f"test/tooling code imports `{shown}`; use `{tmod}`'s public API "
                         f"(or keep each module's seeds and factories inside that module)", mod.name, tmod)
            return
        self.deps[mod.name][tmod]["public" if is_public else "internal"].add(self.rel(path))
        if is_public:
            return
        self.internal_heads[tmod][head] += 1
        public_path =".".join(self.prefix + [tmod, self.cfg["public"][0]])
        if head in self.data_layers and internal_rule == "MM101":
            self.add("MM201", "error", path, line,
                     f"`{mod.name}` imports `{shown}` - another module's data layer. "
                     f"Ask `{tmod}` through its public API and keep only the id.", mod.name, tmod)
        else:
            what = "the module root" if head is None else f"internal `{head}`"
            how = "imports" if internal_rule == "MM101" else "dynamically imports"
            self.add(internal_rule, "error", path, line,
                     f"`{mod.name}` {how} `{shown}` ({what} of `{tmod}`). "
                     f"Only `{public_path}` may be imported.", mod.name, tmod)

    def check_own_import(self, mod, path, kind, node, head, local, own_model_names):
        if kind["test"] or kind["migration"]:
            return
        if head == "models":
            own_model_names.add(local)
        if kind["http"] and head in ("models", "repositories"):
            self.add("MM302", "warning", path, node.lineno,
                     f"HTTP layer imports `{head}` directly; go through the module's services "
                     f"(writes) and selectors/services (reads).", mod.name)
        if kind["public"] and head == "models" and kind["init"]:
            self.add("MM403", "error", path, node.lineno,
                     f"public API re-exports ORM model `{local}`; expose a DTO or ids instead, "
                     f"otherwise callers can query and join this module's tables.", mod.name)

    def check_framework_import(self, mod, path, kind, node, dotted, imported):
        if kind["test"]:
            return
        full = f"{dotted}.{imported}" if imported else dotted
        if kind["service"]:
            if matches(dotted, imported, WEB_HARD):
                self.add("MM304", "error", path, node.lineno,
                         f"service imports `{full}`; services must not know about HTTP "
                         f"(take plain values, return domain objects/DTOs, raise domain exceptions).",
                         mod.name)
            elif matches(dotted, imported, WEB_SOFT):
                self.add("MM304", "warning", path, node.lineno,
                         f"service imports `{full}`; prefer framework-free domain exceptions/validation "
                         f"so the service stays reusable outside HTTP.", mod.name)
        if not kind["migration"] and any(dotted == t or dotted.startswith(t + ".") for t in TEST_CLIENTS):
            if imported in ("APIClient", "Client", "RequestFactory", "APIRequestFactory") \
                    or dotted.endswith(".client"):
                self.add("MM402", "error", path, node.lineno,
                         f"`{full}` used outside tests: calling the app over HTTP from inside the app. "
                         f"Call the other module's public API in memory.", mod.name)

    # ---- AST checks ------------------------------------------------------- #
    def check_ast(self, mod, path, kind, tree, names, own_model_names):
        if kind["migration"]:
            self.check_migration(mod, path, tree)
            return
        seen = set()

        def once(rule, line):
            if (rule, line) in seen:
                return False
            seen.add((rule, line))
            return True

        parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}

        def enclosing(node, types):
            while node in parents:
                node = parents[node]
                if isinstance(node, types):
                    return node
            return None

        funcs = (ast.FunctionDef, ast.AsyncFunctionDef)
        returned_orm_lines = set()
        if kind["public"]:
            for node in ast.walk(tree):
                if isinstance(node, ast.Return) and node.value is not None and any(
                        isinstance(n, ast.Attribute) and n.attr == "objects" for n in ast.walk(node.value)):
                    fn = enclosing(node, funcs)
                    returned_orm_lines.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
                    self.add("MM403", "error", path, node.lineno,
                             f"public function `{fn.name if fn else '?'}()` returns the result of an ORM "
                             f"query; return a DTO (frozen dataclass) or primitives.", mod.name)

        for node in ast.walk(tree):
            # ---- calls ---------------------------------------------------- #
            if isinstance(node, ast.Call):
                fname = call_name(node)
                if fname in RELATION_FIELDS:
                    self.check_relation(mod, path, node, fname, names)
                elif fname in GENERIC_RELATIONS:
                    self.add("MM209", "warning", path, node.lineno,
                             f"`{fname}` can point at any model, including other modules' tables. "
                             f"Keep the target inside this module, or store (kind, id) and resolve "
                             f"through the owner's public API.", mod.name)
                elif fname == "get_model":
                    self.check_get_model(mod, path, node)
                elif fname in ("import_module", "__import__"):
                    self.check_dynamic_import(mod, path, kind, node)
                elif fname in ("execute", "executemany", "raw", "RawSQL"):
                    self.check_sql(mod, path, node)
                for kw in node.keywords:
                    if kw.arg == "sender":
                        self.check_signal_sender(mod, path, node, kw.value)
                if kind["http"]:
                    if fname in ORM_SHORTCUTS and once("MM301", node.lineno):
                        self.add("MM301", "error", path, node.lineno,
                                 f"`{fname}()` queries the database from the HTTP layer; the service "
                                 f"should fetch the object and raise a domain NotFound.", mod.name)
                    elif isinstance(node.func, ast.Attribute) and fname in ("save", "delete") \
                            and once("MM309", node.lineno):
                        self.add("MM309", "warning", path, node.lineno,
                                 f"`.{fname}()` called in the HTTP layer (this includes "
                                 f"`serializer.save()`); pass the validated data to a service and let "
                                 f"it persist.", mod.name)
                    elif kind["sqlalchemy"] and isinstance(node.func, ast.Attribute) \
                            and fname in SQLA_SESSION_CALLS and once("MM301", node.lineno):
                        self.add("MM301", "error", path, node.lineno,
                                 f"session `.{fname}()` in the HTTP layer; hand the session to a "
                                 f"service and query there.", mod.name)
            # ---- ORM manager access ------------------------------------------ #
            if isinstance(node, ast.Attribute) and node.attr == "objects":
                if kind["http"] and once("MM301", node.lineno):
                    self.add("MM301", "error", path, node.lineno,
                             "ORM query in the HTTP layer; move it to a service/selector and call that.",
                             mod.name)
                elif kind["serializer"]:
                    fn = enclosing(node, funcs)
                    if fn and (fn.name in SERIALIZER_METHODS or fn.name.startswith("validate")) \
                            and once("MM306", node.lineno):
                        self.add("MM306", "warning", path, node.lineno,
                                 f"ORM query inside serializer `{fn.name}()`; serializers shape data, "
                                 f"services own persistence and business rules.", mod.name)
                elif kind["service"] and mod.has_repo_layer and once("MM307", node.lineno):
                    self.add("MM307", "warning", path, node.lineno,
                             "service queries the ORM directly although this module has "
                             "repositories/selectors; keep queries there.", mod.name)
                elif kind["public"] and node.lineno not in returned_orm_lines and once("MM405", node.lineno):
                    self.add("MM405", "warning", path, node.lineno,
                             "query written inside the public package; the facade should delegate to "
                             "the module's services and only map results to DTOs.", mod.name)
            if kind["http"] and isinstance(node, ast.Attribute) and node.attr == "atomic" \
                    and once("MM308", node.lineno):
                self.add("MM308", "warning", path, node.lineno,
                         "transaction opened in the HTTP layer; a transaction is a business "
                         "boundary and belongs in the service.", mod.name)
            # ---- table names ------------------------------------------------- #
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) \
                    and isinstance(node.value.value, str) \
                    and any(isinstance(t, ast.Name) and t.id == "db_table" for t in node.targets):
                self.check_db_table(mod, path, node)
            # ---- HTTP handlers and generic views ----------------------------- #
            if kind["http"] and isinstance(node, funcs):
                statements, branches = count_statements(node.body)
                max_s, max_b = self.cfg["max_handler_statements"], self.cfg["max_handler_branches"]
                if statements > max_s or branches > max_b:
                    self.add("MM303", "warning", path, node.lineno,
                             f"handler `{node.name}()` has {statements} statements / {branches} branches "
                             f"(limits {max_s}/{max_b}). A handler parses input, calls one service, "
                             f"shapes the response.", mod.name)
            if kind["http"] and isinstance(node, ast.ClassDef):
                bases = {b.attr if isinstance(b, ast.Attribute) else getattr(b, "id", "") for b in node.bases}
                generic = sorted(bases & GENERIC_WRITE_VIEWS)
                defined = {n.name for n in node.body if isinstance(n, funcs)}
                if generic and not (defined & WRITE_HOOKS):
                    self.add("MM310", "warning", path, node.lineno,
                             f"`{node.name}` inherits `{generic[0]}` and overrides no write hook, so "
                             f"creates/updates/deletes go straight from serializer to database. "
                             f"Override the hook and call a service.", mod.name)
            # ---- services ---------------------------------------------------- #
            if kind["service"] and isinstance(node, funcs):
                args = [a.arg for a in node.args.args + node.args.kwonlyargs]
                if "request" in args:
                    self.add("MM304", "warning", path, node.lineno,
                             f"service `{node.name}()` takes `request`; pass the plain values it needs "
                             f"(user id, validated data) so it can be called from anywhere.", mod.name)
                statements, _ = count_statements(node.body)
                if statements > self.cfg["max_service_statements"]:
                    self.add("MM311", "warning", path, node.lineno,
                             f"service `{node.name}()` has {statements} statements (limit "
                             f"{self.cfg['max_service_statements']}); split it into named steps or "
                             f"separate services - one reason to change each.", mod.name)
            if kind["service"] and isinstance(node, ast.ClassDef):
                public_methods = [n for n in node.body if isinstance(n, funcs) and not n.name.startswith("_")]
                if len(public_methods) > self.cfg["max_service_methods"]:
                    self.add("MM311", "warning", path, node.lineno,
                             f"service class `{node.name}` has {len(public_methods)} public methods "
                             f"(limit {self.cfg['max_service_methods']}); it likely has several "
                             f"responsibilities - split by use case.", mod.name)
            # ---- public API contract ----------------------------------------- #
            if kind["public"] and isinstance(node, funcs) and isinstance(parents.get(node), ast.Module) \
                    and not node.name.startswith("_"):
                if node.returns is not None:
                    ann = ast.unparse(node.returns)
                    leaked = [n for n in own_model_names if re.search(rf"\b{re.escape(n)}\b", ann)]
                    if "QuerySet" in ann or leaked:
                        what = "a QuerySet" if "QuerySet" in ann else f"ORM model `{leaked[0]}`"
                        self.add("MM403", "error", path, node.lineno,
                                 f"public function `{node.name}()` returns {what}; return a DTO "
                                 f"(frozen dataclass) or primitives.", mod.name)
                params = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
                if node.returns is None or any(a.annotation is None for a in params):
                    self.add("MM404", "warning", path, node.lineno,
                             f"public function `{node.name}()` is missing type hints; the signature is "
                             f"the contract other modules rely on.", mod.name)
            # ---- localhost HTTP ---------------------------------------------- #
            if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                    and LOCAL_URL_RE.search(node.value) and once("MM402", node.lineno):
                self.add("MM402", "warning", path, node.lineno,
                         "hard-coded local URL in module code; modules talk in memory, not over HTTP.",
                         mod.name)

    def check_relation(self, mod, path, node, fname, names):
        target = node.args[0] if node.args else None
        for kw in node.keywords:
            if kw.arg == "to":
                target = kw.value
        if target is None:
            return
        other, shown = None, ""
        if isinstance(target, ast.Constant) and isinstance(target.value, str):
            if "." in target.value:
                other = self.label_to_other(target.value.split(".")[0], mod.name)
                shown = target.value
        elif isinstance(target, ast.Name) and target.id in names:
            if names[target.id][0] != mod.name:
                other, shown = names[target.id][0], target.id
        else:
            other, shown = self.user_owner_if_foreign(target, mod.name), ast.unparse(target)
        if other:
            self.add("MM202", "error", path, node.lineno,
                     f"`{fname}` to `{shown}` links `{mod.name}`'s table to `{other}`'s table. "
                     f"Store the id (e.g. `<name>_id = models.BigIntegerField(db_index=True)`) and "
                     f"resolve it through `{other}`'s public API.", mod.name, other)

    def check_signal_sender(self, mod, path, node, value):
        other, shown = None, ""
        if isinstance(value, ast.Constant) and isinstance(value.value, str) and "." in value.value:
            other, shown = self.label_to_other(value.value.split(".")[0], mod.name), value.value
        elif not isinstance(value, ast.Name):
            other, shown = self.user_owner_if_foreign(value, mod.name), ast.unparse(value)
        if other:
            self.add("MM208", "error", path, node.lineno,
                     f"signal receiver bound to `{shown}`, a model owned by `{other}`: a hidden "
                     f"dependency on its persistence. Have `{other}` publish an explicit event and "
                     f"subscribe to that.", mod.name, other)

    def check_get_model(self, mod, path, node):
        strs = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
        if not strs:
            return
        other = self.label_to_other(strs[0].split(".")[0], mod.name)
        if other:
            self.add("MM205", "error", path, node.lineno,
                     f"`get_model({', '.join(repr(s) for s in strs)})` reaches `{other}`'s model by "
                     f"name - the same coupling as importing it.", mod.name, other)

    def check_dynamic_import(self, mod, path, kind, node):
        if not (node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
            return
        hit = self.resolve(node.args[0].value)
        if hit and hit[0] != mod.name:
            inner = list(hit[1])
            self.cross_module_import(mod, path, kind, node.lineno, hit[0], inner,
                                     inner[0] if inner else None, "MM102")

    def check_sql(self, mod, path, node):
        labels = sorted(self.by_label, key=len, reverse=True)
        for sub in ast.walk(node):
            if not (isinstance(sub, ast.Constant) and isinstance(sub.value, str)):
                continue
            for table in SQL_TABLE_RE.findall(sub.value):
                owner = next((self.by_label[l] for l in labels if table.lower().startswith(l + "_")), None)
                if owner and owner != mod.name:
                    self.add("MM204", "error", path, node.lineno,
                             f"raw SQL references table `{table}` owned by `{owner}`.", mod.name, owner)

    def check_db_table(self, mod, path, node):
        table = node.value.value.replace('"', "").replace("`", "").lower()
        owners = {mod.label.lower(), mod.name.lower()}
        schema, _, bare = table.rpartition(".")
        ok = (schema in owners) if schema else any(bare == o or bare.startswith(o + "_") for o in owners)
        if not ok:
            self.add("MM206", "warning", path, node.lineno,
                     f"table `{node.value.value}` does not carry `{mod.name}`'s name (prefix "
                     f"`{mod.label}_` or schema `{mod.label}`), so nobody can tell from the database "
                     f"which module owns it.", mod.name)

    def check_migration(self, mod, path, tree):
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "dependencies" for t in node.targets)):
                continue
            for el in getattr(node.value, "elts", []):
                other = None
                if isinstance(el, ast.Tuple) and el.elts and isinstance(el.elts[0], ast.Constant):
                    other = self.label_to_other(str(el.elts[0].value), mod.name)
                elif isinstance(el, ast.Call) and "swappable_dependency" in ast.unparse(el.func):
                    if self.user_module and self.user_module != mod.name:
                        other = self.user_module
                if other:
                    self.add("MM203", "info", path, node.lineno,
                             f"migration depends on `{other}`. Harmless if the models no longer link "
                             f"(squash to drop it); otherwise see MM202.", mod.name, other)

    def check_shared_file(self, path: Path):
        tree = self.parse(path)
        if tree is None:
            return
        rel_parts = path.relative_to(self.root).parts
        if self.is_test(rel_parts[:-1], path.stem):
            return
        for node, dotted, imported, _ in self.imports_of(tree, list(rel_parts[:-1])):
            target = self.target_of(dotted, imported)
            if target:
                self.add("MM104", "error", path, node.lineno,
                         f"shared code imports module `{target[0]}`; the shared kernel must not depend "
                         f"on any module (move the code into the module or invert the dependency).",
                         "shared", target[0])
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            if not any(ast.unparse(b) in ("models.Model", "Model") for b in node.bases):
                continue
            abstract = any(
                isinstance(meta, ast.ClassDef) and meta.name == "Meta" and any(
                    isinstance(s, ast.Assign) and isinstance(s.value, ast.Constant) and s.value.value is True
                    and any(isinstance(t, ast.Name) and t.id == "abstract" for t in s.targets)
                    for s in meta.body)
                for meta in node.body)
            if not abstract:
                self.add("MM207", "error", path, node.lineno,
                         f"`{node.name}` is a concrete model in the shared kernel: a table every module "
                         f"can read and join. Give it to one owning module (reference data is a module "
                         f"too) and expose it through that module's public API.", "shared")

    def check_outside_file(self, path: Path):
        rel_parts = path.relative_to(self.root).parts
        if self.is_test(rel_parts[:-1], path.stem):
            return
        tree = self.parse(path)
        if tree is None:
            return
        for node, dotted, imported, _ in self.imports_of(tree, list(rel_parts[:-1])):
            target = self.target_of(dotted, imported)
            if target is None:
                continue
            tmod, inner, head = target
            if head is None or head in self.public or any(seg in WIRING for seg in inner):
                continue
            shown = ".".join(self.prefix + [tmod] + inner)
            self.add("MM105", "error", path, node.lineno,
                     f"`{self.rel(path)}` is outside every module yet imports `{shown}`. Code that "
                     f"needs a module's internals belongs in that module; anything else uses its "
                     f"public API. (Routing/app wiring is exempt.)", OUTSIDE, tmod)

    def check_modules(self):
        used_by = defaultdict(set)
        for a, targets in self.deps.items():
            for b in targets:
                used_by[b].add(a)
        public_dir = self.cfg["public"][0]
        self.note_undeclared_interface()
        for mod in self.modules.values():
            if mod.has_http and not mod.has_services:
                self.add("MM305", "warning", mod.path, 0,
                         f"`{mod.name}` has an HTTP layer but no service layer.", mod.name)
            if used_by[mod.name] and not mod.has_public:
                self.add("MM401", "error", mod.path, 0,
                         f"`{mod.name}` is used by {', '.join(sorted(used_by[mod.name]))} but exposes "
                         f"no public API (`{mod.name}/{public_dir}/`).", mod.name)
        all_files = sum(m.n_files for m in self.modules.values())
        if len(self.modules) == 1:
            self.notes.append("only one module found: with a single module there are no boundaries to "
                              "check, so the domain and database scores say nothing - this is a plain "
                              "monolith until a second module exists")
        elif all_files >= 20:
            big = max(self.modules.values(), key=lambda m: m.n_files)
            if big.n_files / all_files >= 0.6:
                self.add("MM108", "warning", big.path, 0,
                         f"`{big.name}` holds {big.n_files} of the {all_files} module files "
                         f"({big.n_files / all_files:.0%}). One dominant module with small satellites is "
                         f"a monolith in disguise - confirm it is a single cohesive capability.", big.name)
        for a, targets in self.deps.items():
            total = max(1, self.modules[a].n_files)
            for b, sites in targets.items():
                n = len(sites["public"] | sites["internal"])
                share = n / total
                if n >= self.cfg["chatty_files"] or (n >= 4 and share >= 0.4):
                    self.add("MM106", "warning", self.modules[a].path, 0,
                             f"`{a}` touches `{b}` from {n} of its {total} files ({share:.0%}). Modules "
                             f"this chatty usually have the boundary in the wrong place - merge them, "
                             f"or move the behaviour to where the data lives.", a, b)

    def note_undeclared_interface(self):
        """A project whose modules talk only through `<module>/api.py` is modular under another name.

        The findings are still reported (the name is not declared), but say so plainly instead of
        letting a naming difference read as coupling. Never fires for services/models/views: calling
        those "public" would be the cheat this checker exists to catch.
        """
        heads = {h for per in self.internal_heads.values() for h in per}
        if len(heads) != 1:
            return
        head = next(iter(heads))
        not_an_interface = self.data_layers | self.http_names | SERVICE_NAMES | {"serializers", "admin", "urls"}
        targets = sorted(self.internal_heads)
        if head is None or head in not_an_interface:
            return
        if not all((self.modules[t].path / f"{head}.py").is_file() for t in targets):
            return
        sites = sum(per[head] for per in self.internal_heads.values())
        self.notes.append(
            f"all {sites} cross-module imports in this project go through `<module>.{head}` "
            f"({', '.join(targets)}). That looks like a public interface under another name. If "
            f"`{head}.py` really is each module's facade (plain data in and out, no models), declare it "
            f"with {{\"public\": [\"{head}\"]}} in modmono.json and re-run: the MM101/MM401 findings then "
            f"reflect naming, not coupling. If it is not a facade, they stand as reported.")

    # ---- Liskov substitution -------------------------------------------- #
    def check_liskov(self):
        """A subclass must be usable wherever its base is expected (SOLID's L).

        Only classes whose base is defined in this project are checked - overriding a framework
        hook (`APIView.get`, `Model.save`) follows the framework's contract, not ours. Statically
        visible breaks: an override that cannot accept every call the base accepts (MM312), an
        override that throws away concrete inherited behaviour (MM313), and service code that asks
        "which subtype is this?" instead of relying on the base contract (MM314).
        """
        classes = defaultdict(list)          # name -> [(ClassDef, path, module)]
        files = []
        for mod in self.modules.values():
            files += [(p, mod.name) for p in iter_py(mod.path)]
        for d in self.shared_dirs:
            files += [(p, "shared") for p in iter_py(d)]
        parsed = []
        for path, module in files:
            parts = path.relative_to(self.root).parts
            if self.is_test(parts[:-1], path.stem) or "migrations" in parts:
                continue
            tree = self.parse(path)
            if tree is None:
                continue
            parsed.append((path, module, tree))
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    classes[node.name].append((node, path, module))

        def base_of(expr):
            name = expr.attr if isinstance(expr, ast.Attribute) else getattr(expr, "id", None)
            hits = classes.get(name or "", [])
            return hits[0][0] if len(hits) == 1 else None     # ambiguous names are skipped

        def ancestors(cls, seen=None):
            seen = set() if seen is None else seen
            for b in cls.bases:
                base = base_of(b)
                if base is not None and base is not cls and id(base) not in seen:
                    seen.add(id(base))
                    yield base
                    yield from ancestors(base, seen)

        def methods(cls):
            return {n.name: n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

        def real_body(fn):
            return [s for s in fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]

        def is_abstract(fn):
            if any("abstractmethod" in ast.unparse(d) for d in fn.decorator_list):
                return True
            body = real_body(fn)
            return not body or all(isinstance(s, (ast.Pass, ast.Raise)) for s in body)

        def refuses(fn):
            body = real_body(fn)
            return len(body) == 1 and isinstance(body[0], ast.Raise) and body[0].exc is not None and \
                re.search(r"NotImplemented|NotSupported|Unsupported", ast.unparse(body[0].exc)) is not None

        def is_exception(cls):
            names = [ast.unparse(b) for b in cls.bases] + \
                    [ast.unparse(b) for a in ancestors(cls) for b in a.bases]
            return cls.name.endswith(("Error", "Exception")) or any(
                n.endswith(("Error", "Exception")) for n in names)

        for cls_list in classes.values():
            for cls, path, module in cls_list:
                chain = list(ancestors(cls))
                if not chain:
                    continue
                inherited = {}
                for anc in reversed(chain):          # nearest ancestor wins
                    inherited.update(methods(anc))
                for name, fn in methods(cls).items():
                    base_fn = inherited.get(name)
                    if base_fn is None or (name.startswith("__") and name.endswith("__")):
                        continue
                    problem = signature_break(base_fn, fn)
                    if problem:
                        self.add("MM312", "warning", path, fn.lineno,
                                 f"`{cls.name}.{name}()` {problem}, so code written against the base "
                                 f"breaks when it receives a `{cls.name}`. Keep the base's parameters (add "
                                 f"new ones only with defaults).", module)
                    if refuses(fn) and not is_abstract(base_fn):
                        self.add("MM313", "warning", path, fn.lineno,
                                 f"`{cls.name}.{name}()` only raises, refusing behaviour its base implements. "
                                 f"A subtype that cannot do what the base does is not a subtype - split the "
                                 f"base into a smaller port, or use composition.", module)

        subtypes = {name for name, hits in classes.items() if len(hits) == 1
                    and list(ancestors(hits[0][0])) and not is_exception(hits[0][0])}
        for path, module, tree in parsed:
            dirs = path.relative_to(self.root).parts[:-1]
            if not (is_service_name(path.stem) or any(d in SERVICE_NAMES for d in dirs)):
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and call_name(node) in ("isinstance", "issubclass") \
                        and len(node.args) == 2:
                    targets = node.args[1].elts if isinstance(node.args[1], ast.Tuple) else [node.args[1]]
                    hit = next((t for t in targets if (t.attr if isinstance(t, ast.Attribute)
                                                       else getattr(t, "id", "")) in subtypes), None)
                    if hit is not None:
                        self.add("MM314", "warning", path, node.lineno,
                                 f"`{ast.unparse(node)}` branches on the concrete subtype "
                                 f"`{ast.unparse(hit)}`. Callers should rely on the base contract; move the "
                                 f"varying behaviour into a method each subtype implements.", module)

    def check_cycles(self):
        graph = {m: sorted(self.deps.get(m, {})) for m in self.modules}
        index, low, stack, on, sccs, counter = {}, {}, [], set(), [], [0]

        def strong(v):
            index[v] = low[v] = counter[0]
            counter[0] += 1
            stack.append(v)
            on.add(v)
            for w in graph[v]:
                if w not in index:
                    strong(w)
                    low[v] = min(low[v], low[w])
                elif w in on:
                    low[v] = min(low[v], index[w])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1:
                    sccs.append(sorted(comp))

        for v in graph:
            if v not in index:
                strong(v)
        for comp in sccs:
            edges = [f"{a}->{b}" for a in comp for b in graph[a] if b in comp]
            shown = ", ".join(edges[:8]) + (f", ... (+{len(edges) - 8} more)" if len(edges) > 8 else "")
            self.add("MM103", "error", self.modules[comp[0]].path, 0,
                     f"dependency cycle among {{{', '.join(comp)}}}: {shown}. Break it with an event "
                     f"(the lower module publishes, the higher one subscribes), or merge the modules "
                     f"if they cannot live apart.", comp[0], comp[1])

    # ---- scoring ---------------------------------------------------------- #
    def score(self):
        lost = defaultdict(int)
        for f in self.findings:
            if f.severity in ("error", "warning"):
                lost[f.category] += CYCLE_PENALTY if f.rule == "MM103" else WEIGHTS[f.category][f.severity]
        table = {}
        for key, (title, budget) in CATEGORIES.items():
            table[key] = {"title": title, "max": budget, "score": max(0, budget - lost[key]),
                          "errors": sum(f.category == key and f.severity == "error" for f in self.findings),
                          "warnings": sum(f.category == key and f.severity == "warning" for f in self.findings)}
        total = sum(v["score"] for v in table.values())
        gates = [f"{CATEGORIES[c][0]}: {table[c]['errors']} error(s)"
                 for c in HARD_GATE_CATEGORIES if table[c]["errors"]]
        return table, total, gates


# --------------------------------------------------------------------------- #
# Baseline ratchet
# --------------------------------------------------------------------------- #
def fingerprint(f: Finding) -> str:
    return "|".join((f.rule, f.file, f.module, f.target))


def new_since(findings, baseline: dict) -> list:
    """Errors/warnings beyond what the baseline already recorded (line numbers ignored)."""
    budget = dict(baseline)
    fresh = []
    for f in findings:
        if f.severity not in ("error", "warning"):
            continue
        key = fingerprint(f)
        if budget.get(key, 0) > 0:
            budget[key] -= 1
        else:
            fresh.append(f)
    return fresh


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #
def render_text(an: Analyzer, table, total, gates, min_score, passed, fresh, overrides, weakened) -> str:
    out = []
    w = out.append
    w("MODULAR MONOLITH BOUNDARY CHECK")
    w(f"project      : {an.root}")
    w(f"modules root : {an.rel(an.modules_root) or '.'}   import prefix: {'.'.join(an.prefix) or '(none)'}")
    used = {b for targets in an.deps.values() for b in targets}
    w(f"modules ({len(an.modules)}) : " + ", ".join(
        f"{m.name}{' [used by others, no public API]' if (m.name in used and not m.has_public) else ''}"
        for m in an.modules.values()))
    if an.user_module:
        w(f"user model   : owned by `{an.user_module}`")
    if overrides:
        w("config       : " + ", ".join(f"{k}={v!r}" for k, v in overrides.items() if k != "allow"))
    if weakened:
        w(f"!! WEAKENED THRESHOLDS: {', '.join(weakened)} - this run is easier to pass than the default; "
          f"say so when reporting the score")
    w("")
    w("DEPENDENCIES (importer -> imported: files via public API / files via internals)")
    if not an.deps:
        w("  none - modules do not import each other")
    for a in sorted(an.deps):
        for b in sorted(an.deps[a]):
            s = an.deps[a][b]
            w(f"  {a} -> {b}: {len(s['public'])} / {len(s['internal'])}"
              + ("   <-- boundary broken" if s["internal"] else ""))
    w("")
    order = {"error": 0, "warning": 1, "accepted": 2, "info": 3}
    for key, (title, _) in CATEGORIES.items():
        items = sorted((f for f in an.findings if f.category == key),
                       key=lambda f: (order[f.severity], f.file, f.line))
        if not items:
            continue
        w(title.upper())
        for f in items:
            w(f"  [{f.severity:<8}] {f.rule} {f.file}:{f.line}" if f.line else f"  [{f.severity:<8}] {f.rule} {f.file}")
            w(f"             {f.message}")
            if f.reason:
                w(f"             accepted because: {f.reason}")
        w("")
    for note in an.notes:
        w(f"note: {note}")
    w("STATIC SCORE (a ceiling - judgement can only lower it)")
    for row in table.values():
        w(f"  {row['title']:<28} {row['score']:>3} / {row['max']:<3}  "
          f"({row['errors']} errors, {row['warnings']} warnings)")
    w(f"  {'TOTAL':<28} {total:>3} / 100   (minimum {min_score})")
    errors = sum(f.severity == "error" for f in an.findings)
    warnings = sum(f.severity == "warning" for f in an.findings)
    accepted = sum(f.severity == "accepted" for f in an.findings)
    w(f"  open findings: {errors} errors, {warnings} warnings, {accepted} accepted exceptions  "
      f"(track these while refactoring - a category score cannot go below 0)")
    for g in gates:
        w(f"  HARD GATE BROKEN - {g}")
    w("")
    if fresh is not None:
        w(f"NEW SINCE BASELINE: {len(fresh)}")
        for f in fresh:
            w(f"  [{f.severity:<8}] {f.rule} {f.file}:{f.line}  {f.message}")
        w("")
        absolute = total >= min_score and not gates
        w("RESULT: " + ("PASS" if passed else "FAIL") + " (ratchet: nothing new allowed)"
          + ("" if absolute else f" - absolute score {total}/100 is still below the bar"))
    else:
        w("RESULT: " + ("PASS" if passed else "FAIL"))
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Check modular-monolith boundaries in a Python backend.")
    ap.add_argument("root", help="project root (the folder that holds manage.py / the source tree)")
    ap.add_argument("--modules-root", help="folder that contains one package per module, relative to root")
    ap.add_argument("--import-prefix", help="dotted prefix modules are imported with, e.g. 'apps' ('' for none)")
    ap.add_argument("--config", help="path to modmono.json (default: <root>/modmono.json if present)")
    ap.add_argument("--min-score", type=int, help="minimum total score to pass (default 90)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--write-baseline", metavar="FILE", help="record current findings as the accepted baseline")
    ap.add_argument("--baseline", metavar="FILE", help="pass if no finding is new compared with this baseline")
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
    cfg = dict(DEFAULTS)
    cfg_path = Path(args.config) if args.config else root / "modmono.json"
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
    if args.modules_root is not None:
        cfg["modules_root"] = args.modules_root
    if args.import_prefix is not None:
        cfg["import_prefix"] = args.import_prefix
    if args.min_score is not None:
        cfg["min_score"] = args.min_score
    overrides = {k: v for k, v in cfg.items() if v != DEFAULTS[k]}
    weakened = sorted(k for k, direction in WEAKENING.items() if k in overrides and (
        cfg[k] < DEFAULTS[k] if direction == "lower" else cfg[k] > DEFAULTS[k]))

    try:
        an = Analyzer(root, cfg).run()
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    table, total, gates = an.score()
    passed = total >= cfg["min_score"] and not gates
    fresh = None
    if args.write_baseline:
        counts = defaultdict(int)
        for f in an.findings:
            if f.severity in ("error", "warning"):
                counts[fingerprint(f)] += 1
        Path(args.write_baseline).write_text(json.dumps(
            {"total": total, "findings": dict(sorted(counts.items()))}, indent=2), encoding="utf-8")
        print(f"baseline written: {args.write_baseline} ({sum(counts.values())} findings, score {total})",
              file=sys.stderr)
    if args.baseline:
        try:
            baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))["findings"]
        except (OSError, ValueError, KeyError) as exc:
            print(f"error: cannot read baseline {args.baseline}: {exc}", file=sys.stderr)
            return 2
        fresh = new_since(an.findings, baseline)
        passed = not fresh
    if args.json:
        print(json.dumps({
            "passed": passed, "total": total, "min_score": cfg["min_score"], "hard_gates_broken": gates,
            "errors": sum(f.severity == "error" for f in an.findings),
            "warnings": sum(f.severity == "warning" for f in an.findings),
            "categories": table,
            "config_overrides": overrides,
            "config_weakened": weakened,
            "modules": {m.name: {"label": m.label, "has_public_api": m.has_public,
                                 "has_services": m.has_services, "has_http": m.has_http, "files": m.n_files}
                        for m in an.modules.values()},
            "dependencies": {a: {b: {"public_files": len(s["public"]), "internal_files": len(s["internal"])}
                                 for b, s in t.items()} for a, t in an.deps.items()},
            "findings": [f.as_dict() for f in an.findings],
            "new_since_baseline": None if fresh is None else [f.as_dict() for f in fresh],
            "notes": an.notes,
        }, indent=2, ensure_ascii=False))
    else:
        print(render_text(an, table, total, gates, cfg["min_score"], passed, fresh, overrides, weakened))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
