"""Reading an uploaded table - Excel (.xlsx), CSV or XML - into plain rows. Generic: no module, no business rule.

Every row comes back as {column: text} with column names normalised ("Make name (EN)" -> "make_name_en").
XML rows are the elements named in `row_tags`; a row's columns are its attributes and leaf children, plus the
attributes of its ancestors prefixed with the ancestor's tag, so <make name_en="Kia"><model name_en="Rio"/></make>
gives {"make_name_en": "Kia", "name_en": "Rio"}. XML is parsed with defusedxml (no entities, no external DTDs).
"""
import csv
import io
import re
from collections.abc import Iterable

from shared.exceptions import RuleViolation

MAX_BYTES = 5 * 1024 * 1024
FORMATS = ("xlsx", "csv", "xml")


def normalise(name: str) -> str:
    text = re.sub(r"[()\[\]]", " ", str(name or "").strip().lower())
    return re.sub(r"[\s\-./]+", "_", text).strip("_")


def file_format(filename: str) -> str:
    extension = (filename or "").rsplit(".", 1)[-1].lower()
    if extension not in FORMATS:
        raise RuleViolation("Upload an Excel (.xlsx), CSV or XML file.", details={"field": "file"})
    return extension


def read_table(upload, *, row_tags: Iterable[str] = ("row",), max_rows: int = 5000) -> list[dict[str, str]]:
    """The upload's rows (header row excluded). Raises RuleViolation for an unreadable, too large or empty file."""
    if getattr(upload, "size", 0) > MAX_BYTES:
        raise RuleViolation("The file is larger than 5 MB.", details={"field": "file"})
    kind = file_format(getattr(upload, "name", ""))
    raw = upload.read(MAX_BYTES + 1)
    try:
        rows = {"xlsx": _xlsx, "csv": _csv, "xml": lambda data: _xml(data, set(row_tags))}[kind](raw)
    except RuleViolation:
        raise
    except Exception as error:  # a damaged or mislabelled file: say so without leaking the parser's details
        raise RuleViolation("This file cannot be read. Check that it is a valid Excel, CSV or XML file.",
                            details={"field": "file"}) from error
    rows = [row for row in rows if any(value for value in row.values())]
    if not rows:
        raise RuleViolation("The file has no rows.", details={"field": "file"})
    if len(rows) > max_rows:
        raise RuleViolation(f"At most {max_rows} rows per file.", details={"field": "file"})
    return rows


def _clean(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def _xlsx(data: bytes) -> list[dict[str, str]]:
    from openpyxl import load_workbook

    book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    sheet = book.worksheets[0]
    lines = sheet.iter_rows(values_only=True)
    header = [normalise(cell) for cell in next(lines, ())]
    rows = [{key: _clean(value) for key, value in zip(header, line, strict=False) if key} for line in lines]
    book.close()
    return rows


def _csv(data: bytes) -> list[dict[str, str]]:
    for encoding in ("utf-8-sig", "cp1256"):  # Excel on Arabic Windows saves CSV in cp1256
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise RuleViolation("Save the CSV as UTF-8.", details={"field": "file"})
    sample = text[:4096]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    return [{normalise(key): _clean(value) for key, value in row.items() if key} for row in reader]


def _xml(data: bytes, row_tags: set[str]) -> list[dict[str, str]]:
    from defusedxml import ElementTree

    root = ElementTree.fromstring(data)
    rows: list[dict[str, str]] = []

    def walk(element, inherited: dict[str, str]) -> None:
        tag = normalise(element.tag)
        if tag in row_tags:
            row = dict(inherited)
            row.update({normalise(key): _clean(value) for key, value in element.attrib.items()})
            row.update({normalise(child.tag): _clean(child.text) for child in element if len(child) == 0})
            rows.append(row)
        nested = {**inherited, **{f"{tag}_{normalise(k)}": _clean(v) for k, v in element.attrib.items()}}
        for child in element:
            if len(child) or child.attrib or normalise(child.tag) in row_tags:
                walk(child, nested)

    walk(root, {})
    return rows
