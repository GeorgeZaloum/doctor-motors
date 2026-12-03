"""One response envelope for the whole API: {"success": bool, "data" | "error": ...}."""
from typing import Any

from rest_framework.response import Response


def ok(data: Any = None, status: int = 200) -> Response:
    return Response({"success": True, "data": data}, status=status)


def created(data: Any = None) -> Response:
    return ok(data, status=201)


def no_content() -> Response:
    return Response(status=204)


def error_body(code: str, message: str, details: Any = None) -> dict:
    return {"success": False, "error": {"code": code, "message": message, "details": details}}
