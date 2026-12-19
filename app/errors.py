from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    def __init__(self, code: str, message: str, details: list | None = None):
        super().__init__(message)
        self.code = code
        self.details = details or []


ERROR_STATUS = {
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
    "NON_WORKING_DAY": 422,
    "VALIDATION_ERROR": 422,
}


ISSUE_NAMES = {
    "missing": "required",
    "greater_than_equal": "minimum",
    "less_than_equal": "maximum",
    "string_too_short": "minimum",
    "string_too_long": "maximum",
    "literal_error": "enum",
    "int_parsing": "format",
    "datetime_parsing": "format",
}


def error_response(code: str, message: str, details: list, status_code: int):
    headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details,
                "request_id": uuid4().hex,
            }
        },
    )


def add_error_handlers(app: FastAPI):
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, error: AppError):
        status_code = ERROR_STATUS.get(error.code, 400)
        return error_response(error.code, str(error), error.details, status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, error: RequestValidationError):
        details = []
        for item in error.errors():
            field_parts = item.get("loc", ())[1:]
            field = ".".join(str(part) for part in field_parts)
            details.append(
                {
                    "field": field,
                    "issue": ISSUE_NAMES.get(item.get("type"), "format"),
                    "message": item.get("msg", "Некорректное значение"),
                }
            )
        return error_response(
            "VALIDATION_ERROR", "Некорректные данные запроса", details, 422
        )

    @app.exception_handler(Exception)
    async def unknown_error_handler(request: Request, error: Exception):
        import logging

        logging.getLogger(__name__).exception("Ошибка при обработке запроса")
        return error_response(
            "INTERNAL_ERROR", "Внутренняя ошибка сервера", [], 500
        )
