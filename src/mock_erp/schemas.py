from datetime import date
from typing import Annotated, Generic, Literal, Self, TypeVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

T = TypeVar("T")
MOCK_API_TITLE = "供应链模拟接口"
NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Money = Annotated[float, Field(ge=0, allow_inf_nan=False)]
CreditRating = Literal["A", "B", "C", "D"]


class Success(BaseModel, Generic[T]):
    code: Literal[200] = 200
    message: Literal["success"] = "success"
    data: T


class Failure(BaseModel):
    code: int
    message: str
    data: None = None


class Page(BaseModel, Generic[T]):
    records: list[T]
    total: int
    current: int
    size: int
    pages: int


class PageQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current: int = Field(default=1, ge=1)
    size: int = Field(default=10, ge=1, le=100)


class SupplierQuery(PageQuery):
    name: NonBlank | None = Field(default=None, description="按名称模糊匹配", examples=["华东"])
    supplierCode: str | None = Field(default=None, min_length=1, description="按供应商编码精确匹配", examples=["SUP-201"])
    status: int | None = Field(default=None, ge=0, le=1)
    creditRating: Literal["A", "B", "C", "D"] | None = None


class PartQuery(PageQuery):
    name: NonBlank | None = Field(default=None, description="按名称模糊匹配", examples=["火花塞"])
    partCode: str | None = Field(default=None, min_length=1, description="按单品编码精确匹配", examples=["PART-301"])
    category: str | None = None
    supplierId: int | None = Field(default=None, gt=0)


class InventoryQuery(PageQuery):
    partName: str | None = Field(default=None, min_length=1, examples=["火花塞"])
    partCode: str | None = Field(default=None, min_length=1, examples=["PART-301"])
    warehouseCode: str | None = Field(default=None, min_length=1, examples=["SH"])
    warehouseLocation: str | None = Field(default=None, min_length=1, examples=["SH-A01"])


class OrderDateQuery(BaseModel):
    startDate: date | None = None
    endDate: date | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> Self:
        if self.startDate and self.endDate and self.startDate > self.endDate:
            raise ValueError("startDate 不能晚于 endDate")
        return self


class PurchaseOrderQuery(PageQuery, OrderDateQuery):
    orderNumber: str | None = Field(default=None, min_length=1, examples=["PO20261120001"])
    supplierId: int | None = Field(default=None, gt=0, examples=[201])
    status: int | None = Field(default=None, ge=0, le=4)


class SupplierSummary(BaseModel):
    id: int
    supplierCode: NonBlank
    name: NonBlank
    status: Literal[0, 1] = 1
    creditRating: CreditRating | None = None


class SupplierContact(BaseModel):
    contactPerson: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None


class Supplier(SupplierSummary, SupplierContact):
    pass


class SupplierCreate(SupplierContact):
    model_config = ConfigDict(extra="forbid")

    supplierCode: NonBlank
    name: NonBlank
    status: Literal[0, 1] = 1
    creditRating: CreditRating | None = None


class StatusUpdate(BaseModel):
    id: int
    status: int


class PartSummary(BaseModel):
    id: int
    partCode: str
    name: str
    unit: str
    purchasePrice: float
    category: str


class Part(PartSummary):
    supplierId: int | None = None


class PartAttributes(BaseModel):
    model: str | None = None
    specification: str | None = None
    suggestedRetailPrice: Money | None = None
    stockWarningValue: int | None = Field(default=None, ge=0)
    description: str | None = None


class PartDetail(Part, PartAttributes):
    pass


class PartCreate(PartAttributes):
    model_config = ConfigDict(extra="forbid")

    partCode: NonBlank
    name: NonBlank
    purchasePrice: Money
    unit: NonBlank = "件"
    supplierId: int | None = Field(default=None, gt=0)
    category: NonBlank = "未分类"


class Warehouse(BaseModel):
    warehouseCode: str
    name: str
    company: str


class InventoryRecord(BaseModel):
    id: int
    partId: int
    currentQuantity: int
    reservedQuantity: int
    orderedQuantity: int
    projectedQuantity: int
    safetyStock: int
    warehouseCode: str
    warehouseLocation: str


class InventoryRow(InventoryRecord):
    partDetail: PartSummary


class InventorySummary(BaseModel):
    totalSkuCount: int
    warningCount: int
    totalInventoryValue: float


class OrderLine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    partId: int = Field(gt=0)
    quantity: int = Field(gt=0)
    unitPrice: Money
    remark: str | None = None


class PurchaseOrder(BaseModel):
    id: int
    orderNumber: str
    supplierId: int
    totalAmount: Money
    status: Literal[0, 1, 2, 3, 4]
    orderTime: str = Field(description="单据时间，格式 yyyy-MM-dd HH:mm:ss")
    remark: str | None


class PurchaseOrderDetail(PurchaseOrder):
    orderDetail: list[OrderLine] = Field(min_length=1)


class PurchaseOrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    orderNumber: NonBlank
    totalAmount: Money | None = None
    status: Literal[0, 1, 2, 3, 4] = 0
    remark: str | None = None
    orderDetail: list[OrderLine] = Field(min_length=1)


class OrderStatusUpdate(StatusUpdate):
    orderNumber: str


class OrderSupplierSummary(BaseModel):
    id: int
    supplierCode: str
    name: str


class OrderLineResult(OrderLine):
    orderId: int
    orderNumber: str
    orderTime: str
    partDetail: PartSummary
    supplierDetail: OrderSupplierSummary


class OrderStatistics(BaseModel):
    totalOrders: int
    totalAmount: float
    statusCounts: dict[int, int]


class SeedData(BaseModel):
    suppliers: list[Supplier]
    parts: list[PartDetail]
    warehouses: list[Warehouse]
    inventory: list[InventoryRecord]
    orders: list[PurchaseOrderDetail]
