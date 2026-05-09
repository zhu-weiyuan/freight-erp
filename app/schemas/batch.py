"""批量操作 Pydantic 模型。"""
from typing import Optional, List
from pydantic import BaseModel, Field

from ..models.order import OrderStatus


class BatchStatusUpdate(BaseModel):
    """批量状态更新请求。"""
    order_ids: List[int] = Field(..., min_length=1, max_length=100, description="订单ID列表")
    new_status: OrderStatus = Field(..., description="目标状态")
    skip_invalid: bool = Field(False, description="跳过无法转换的订单（默认全部失败）")


class BatchItemResult(BaseModel):
    """单条批量操作结果。"""
    order_id: int
    order_no: str
    success: bool
    old_status: Optional[str] = None
    new_status: Optional[str] = None
    error: Optional[str] = None


class BatchStatusResponse(BaseModel):
    """批量状态更新响应。"""
    total: int
    succeeded: int
    failed: int
    results: List[BatchItemResult]


class BatchQueryFilter(BaseModel):
    """批量查询过滤器。"""
    status: Optional[OrderStatus] = Field(None, description="按状态筛选")
    port_of_loading: Optional[str] = Field(None, description="按装货港筛选")
    port_of_discharge: Optional[str] = Field(None, description="按卸货港筛选")
    sales_person_id: Optional[int] = Field(None, description="按销售人员筛选")
    operator_id: Optional[int] = Field(None, description="按操作人员筛选")


class BatchQueryResponse(BaseModel):
    """批量查询响应。"""
    total: int
    order_ids: List[int]
    order_nos: List[str]
