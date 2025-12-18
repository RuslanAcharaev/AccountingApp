"""Общие исключения для всех сервисов"""

from typing import Any, Optional


class AccountingAppException(Exception):
    """Базовое исключение для всех ошибок приложения"""

    def __init__(
        self, message: str, status_code: int = 500, details: Optional[dict] = None
    ):
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class NotFoundError(AccountingAppException):
    """Ошибка: pecypc не найден"""

    def __init__(self, resource: str, resource_id: Optional[str] = None):
        message = f"{resource} not found"
        if resource_id:
            message += f" (id: {resource_id})"
        super().__init__(message, status_code=404)


class ValidationError(AccountingAppException):
    """Ошибка валидации данных"""

    def __init__(
        self,
        message: str,
        field: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
    ):
        error_details = details.copy() if details else {}
        if field:
            error_details["field"] = field

        super().__init__(message, status_code=422, details=error_details)

        self._field = field

    @property
    def field(self) -> Optional[str]:
        return self._field


class DatabaseError(AccountingAppException):
    """Ошибка работы c базой данных"""

    def __init__(self, message: str, details: Optional[dict] = None):
        super().__init__(f"Database error: {message}", status_code=500, details=details)


class AuthenticationError(AccountingAppException):
    """Ошибка аутентификации"""

    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, status_code=401)


class AuthorizationError(AccountingAppException):
    """Ошибка авторизации"""

    def __init__(self, message: str = "Access denied"):
        super().__init__(message, status_code=403)
