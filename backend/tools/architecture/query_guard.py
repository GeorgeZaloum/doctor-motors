"""Runtime data-isolation guard: every SQL query may touch only the tables of the module that issued it.

The static checker reads imports. A query can still reach another module's table without an import
it can see - `apps.get_model("billing.Invoice")`, `import_string(...)`, a model re-exported through a
public package, raw SQL. This guard does not care how the code got there: it looks at the SQL itself.

For each query it finds the module whose code issued it (the innermost frame under `apps/<module>/`,
skipping test code) and every module table named in the SQL - quoted or not, in any case, with or
without a schema. A table owned by another module fails the query with `CrossModuleQuery`. Raw SQL from
module code fails too (whatever it names): a statement can build a table name inside itself, which no
reading of its text can follow - so module code queries through the ORM only. Framework tables (auth, sessions, Django internals) and queries
issued from outside every module (the composition root, Django itself) are not checked.

Installed for the whole test suite by the root `conftest.py`, so all ~300 tests double as a data-isolation
test of the code paths they exercise. Wrap any other run with `with connection.execute_wrapper(QueryGuard()):`.
"""
import os
import re
import sys
from pathlib import Path

import django
from django.apps import apps as django_apps

APPS_DIR = Path(__file__).resolve().parents[2] / "apps"
# Every identifier in the statement, quoted or not, any case, schema-qualified or not ("public"."x" -> x).
IDENTIFIER = re.compile(r"[a-z_][a-z0-9_$]*")


class CrossModuleQuery(AssertionError):
    pass


def _module_tables() -> dict[str, str]:
    """table name -> owning module, for every model defined under apps/."""
    owners = {}
    for model in django_apps.get_models(include_auto_created=True):
        path = Path(sys.modules[model.__module__].__file__).resolve()
        if APPS_DIR in path.parents:
            owners[model._meta.db_table] = path.relative_to(APPS_DIR).parts[0]
    return owners


ORM_DIR = os.path.normcase(str(Path(django.__file__).resolve().parent / "db" / "models"))
# Statements Django itself issues around a module's work (transactions), never naming a table.
CONTROL = re.compile(r"\s*(savepoint|release savepoint|rollback|begin|commit|set\s)", re.IGNORECASE)


RAW_ORM = {"RawQuerySet", "RawQuery", "RawSQL"}  # the ORM's own doors to hand-written SQL
# Database functions that run SQL given to them as text: what they read is out of any check's sight, however the
# call was built (a Func told its function name, a string concatenated in the database).
SQL_FROM_TEXT = re.compile(r"\b(query_to_xml\w*|query_to_json\w*|cursor_to_xml\w*|table_to_xml\w*|"
                           r"database_to_xml\w*|schema_to_xml\w*|dblink\w*|xpath|ts_stat|"
                           r"pg_read_\w+|lo_import|lo_export|pg_ls_dir)\s*\(")


def _calling_module() -> tuple[str | None, bool]:
    """(the module whose code issued the query, whether it went through the ORM - and not its raw doors)."""
    frame, through_orm, raw_door = sys._getframe(2), False, False
    while frame is not None:
        filename = frame.f_code.co_filename
        through_orm = through_orm or os.path.normcase(filename).startswith(ORM_DIR)
        owner = frame.f_locals.get("self")
        raw_door = raw_door or type(owner).__name__ in RAW_ORM
        try:
            parts = Path(filename).resolve().relative_to(APPS_DIR).parts
        except ValueError:
            parts = ()
        if parts and "tests" not in parts and "migrations" not in parts:
            return parts[0], through_orm and not raw_door
        frame = frame.f_back
    return None, through_orm and not raw_door


class QueryGuard:
    """Fails a query that leaves its module, and remembers every failure in `violations`: code that
    swallows exceptions (event handlers, the outbox, the missed-reaction replay) cannot hide one - the
    test fixture fails the test at its end if anything was recorded."""

    def __init__(self) -> None:
        self.owners = _module_tables()
        self.violations: list[str] = []

    def _fail(self, message: str) -> None:
        self.violations.append(message)
        raise CrossModuleQuery(message)

    def __call__(self, execute, sql, params, many, context):
        caller, through_orm = _calling_module()
        # Table names can also hide in the parameters (a hand-made expression passing SQL as a value).
        lowered = " ".join([sql.lower(), *(str(p).lower() for p in (params or ()) if isinstance(p, str))])
        several = ";" in sql.strip().rstrip(";")  # "SET ...; SELECT ..." is never the ORM's
        if caller and (several or (not through_orm and not CONTROL.match(sql))):
            # Raw SQL can build a table name inside the statement (query_to_xml, EXECUTE, concatenation), which no
            # reading of the text can follow. Module code reaches the database through the ORM only.
            self._fail(f"Module '{caller}' ran raw SQL; use the ORM on its own models.\nSQL: {sql[:300]}")
        if caller and SQL_FROM_TEXT.search(lowered):
            self._fail(f"Module '{caller}' called a database function that runs SQL from text.\nSQL: {sql[:300]}")
        if caller and re.search(r'\bu&"', lowered):
            # Unicode-escaped names (U&"\0062illing_invoice") would hide a table from the check below.
            self._fail(f"Module '{caller}' used a Unicode-escaped SQL identifier.\nSQL: {sql[:300]}")
        tables = {self.owners[name] for name in IDENTIFIER.findall(lowered) if name in self.owners}
        foreign = tables - {caller} if caller else set()
        if foreign:
            self._fail(f"Module '{caller}' queried a table of {sorted(foreign)} directly. Ask that module "
                       f"through its public API instead.\nSQL: {sql[:300]}")
        return execute(sql, params, many, context)
