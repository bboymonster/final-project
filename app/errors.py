import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class Problem(Exception):
    def __init__(self, code: str, message: str, details: list | None = None):
        super().__init__(message)
        self.code = code
        self.details = details or []


CODES = {
    "INVALID_REQUEST": 400,
    "UNAUTHORIZED": 401,
    "FORBIDDEN": 403,
    "NOT_FOUND": 404,
    "SLOT_TAKEN": 409,
    "BOOKING_LIMIT_REACHED": 409,
    "RESOURCE_INACTIVE": 409,
    "IDEMPOTENCY_MISMATCH": 409,
    "INVALID_STATE": 409,
    "EQUIPMENT_EXISTS": 409,
    "VALIDATION_ERROR": 422,
    "NON_WORKING_DAY": 422,
}

ISSUES = {
    "missing": "required",
    "greater_than_equal": "minimum",
    "less_than_equal": "maximum",
    "string_too_short": "minimum",
    "string_too_long": "maximum",
    "literal_error": "enum",
}


def response(code: str, message: str, details: list, status_code: int) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content={"error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": uuid4().hex,
        }},
    )


async def domain_error(request: Request, error: Problem):
    return response(error.code, str(error), error.details, CODES[error.code])


async def validation_error(request: Request, error: RequestValidationError):
    details = []
    for item in error.errors():
        field = ""
        for part in item["loc"][1:]:
            if isinstance(part, int):
                field += f"[{part}]"
            else:
                field = f"{field}.{part}" if field else part
        details.append({
            "field": field,
            "issue": ISSUES.get(item["type"], "format"),
            "message": "Проверьте значение поля",
        })
    return response("VALIDATION_ERROR", "Некорректные данные запроса", details, 422)


async def http_error(request: Request, error: HTTPException):
    code = "NOT_FOUND" if error.status_code == 404 else "INVALID_REQUEST"
    return response(code, str(error.detail), [], error.status_code)


async def internal_error(request: Request, error: Exception):
    logging.getLogger(__name__).error("Ошибка при обработке запроса", exc_info=error)
    return response("INTERNAL_ERROR", "Внутренняя ошибка сервиса", [], 500)


def add_handlers(app: FastAPI):
    app.add_exception_handler(Problem, domain_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(Exception, internal_error)
