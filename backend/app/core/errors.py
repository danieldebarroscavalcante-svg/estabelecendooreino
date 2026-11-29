from fastapi import HTTPException


class AppError(HTTPException):
    """Error with a stable machine code and a message in Portuguese for the interface."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(status_code=status_code, detail={"code": code, "message": message})


def not_found(message: str = "Não encontrado.") -> AppError:
    return AppError(404, "not_found", message)


def forbidden(message: str = "Você não tem permissão para isso.") -> AppError:
    return AppError(403, "forbidden", message)


def unauthorized(message: str = "Entre de novo para continuar.") -> AppError:
    return AppError(401, "unauthorized", message)


def conflict(code: str, message: str) -> AppError:
    return AppError(409, code, message)


def bad_request(code: str, message: str) -> AppError:
    return AppError(400, code, message)
