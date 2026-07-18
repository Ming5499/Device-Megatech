from typing import Any


def success_response(data: Any) -> dict:
    return {"success": True, "data": data}


def error_response(code: str, message: str, details: dict | None = None) -> dict:
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"success": False, "error": error}
