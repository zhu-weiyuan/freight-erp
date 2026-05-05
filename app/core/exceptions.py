"""自定义异常。"""
from fastapi import HTTPException, status


class FreightFlowError(HTTPException):
    """FreightFlow 业务异常基类。"""

    def __init__(self, code: int, message: str, detail: dict | None = None):
        self.code = code
        self.message = message
        extra = {"code": code, "message": message}
        if detail:
            extra["detail_data"] = detail
        super().__init__(status_code=status.HTTP_400_BAD_REQUEST, detail=extra)


class NotFoundError(FreightFlowError):
    def __init__(self, resource: str, id: int | str):
        super().__init__(code=1001, message=f"{resource}不存在: {id}")


class PermissionDeniedError(FreightFlowError):
    def __init__(self, permission: str):
        super().__init__(code=1002, message=f"缺少权限: {permission}")


class ValidationError(FreightFlowError):
    def __init__(self, field: str, message: str):
        super().__init__(code=1003, message=f"{field}: {message}", detail={"field": field})
