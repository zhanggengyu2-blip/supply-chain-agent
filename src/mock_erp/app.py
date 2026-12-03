from datetime import datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse

from .schemas import (
    T,
    MOCK_API_TITLE,
    Failure,
    InventoryQuery,
    InventoryRecord,
    InventoryRow,
    InventorySummary,
    OrderDateQuery,
    OrderLineResult,
    OrderStatistics,
    OrderStatusUpdate,
    OrderSupplierSummary,
    Page,
    PageQuery,
    Part,
    PartCreate,
    PartDetail,
    PartQuery,
    PurchaseOrder,
    PurchaseOrderDetail,
    PurchaseOrderInput,
    PurchaseOrderQuery,
    SeedData,
    StatusUpdate,
    Success,
    Supplier,
    SupplierCreate,
    SupplierQuery,
    SupplierSummary,
    Warehouse,
)

app = FastAPI(
    title=MOCK_API_TITLE,
    version="0.2.0",
    servers=[{"url": "http://127.0.0.1:9100", "description": "本地模拟服务"}],
)
SEED = SeedData.model_validate_json(
    Path(__file__).with_name("fixtures.json").read_text(encoding="utf-8")
)
# 单进程模拟数据；请求在同一事件循环内读写，进程重启时恢复初始数据。
STATE = SEED.model_copy(deep=True)
LOCAL_TIMEZONE = ZoneInfo("Asia/Shanghai")


@app.exception_handler(HTTPException)
async def business_error(_, exc: HTTPException):
    error = Failure(code=exc.status_code, message=str(exc.detail))
    return JSONResponse(status_code=exc.status_code, content=error.model_dump())


def find_row(records: list[T], record_id: int, label: str) -> T:
    row = next((row for row in records if row.id == record_id), None)
    if row is None:
        raise HTTPException(404, f"{label}不存在")
    return row


def next_id(records) -> int:
    return max((row.id for row in records), default=0) + 1


def inventory_rows(data: SeedData) -> list[InventoryRow]:
    parts_by_id = {part.id: part for part in data.parts}
    return [
        InventoryRow(**record.model_dump(), partDetail=parts_by_id[record.partId])
        for record in data.inventory
    ]


def paginate(records: list[T], query: PageQuery) -> Success[Page[T]]:
    start = (query.current - 1) * query.size
    total = len(records)
    page = Page(
        records=records[start : start + query.size],
        total=total,
        current=query.current,
        size=query.size,
        pages=(total + query.size - 1) // query.size,
    )
    return Success(data=page)


def contains(value: str, keyword: str | None) -> bool:
    return keyword is None or keyword.casefold() in value.casefold()


def response_example(response: Success):
    return {
        200: {
            "content": {
                "application/json": {"example": response.model_dump(mode="json")}
            }
        }
    }


@app.get(
    "/api/suppliers/page",
    tags=["供应商"],
    summary="按名称或编码分页查询供应商",
    responses=response_example(paginate(SEED.suppliers[:1], PageQuery())),
)
async def list_suppliers(query: Annotated[SupplierQuery, Query()]) -> Success[Page[SupplierSummary]]:
    records = [
        supplier
        for supplier in STATE.suppliers
        if contains(supplier.name, query.name)
        and (query.supplierCode is None or supplier.supplierCode == query.supplierCode)
        and (query.status is None or supplier.status == query.status)
        and (query.creditRating is None or supplier.creditRating == query.creditRating)
    ]
    return paginate(records, query)


@app.get(
    "/api/parts/page",
    tags=["单品"],
    summary="按名称或编码分页查询单品",
    responses=response_example(paginate(SEED.parts[:1], PageQuery())),
)
async def list_parts(query: Annotated[PartQuery, Query()]) -> Success[Page[Part]]:
    records = [
        part
        for part in STATE.parts
        if contains(part.name, query.name)
        and (query.partCode is None or part.partCode == query.partCode)
        and (query.category is None or part.category == query.category)
        and (query.supplierId is None or part.supplierId == query.supplierId)
    ]
    return paginate(records, query)


@app.get(
    "/api/warehouses",
    tags=["仓库"],
    summary="查询仓库",
    responses=response_example(Success(data=SEED.warehouses)),
)
async def list_warehouses(
    warehouseCode: Annotated[str | None, Query(min_length=1, examples=["SH"])] = None,
) -> Success[list[Warehouse]]:
    return Success(data=[
        warehouse
        for warehouse in STATE.warehouses
        if warehouseCode is None or warehouse.warehouseCode == warehouseCode
    ])


@app.get(
    "/api/inventory/page",
    tags=["库存"],
    summary="按单品、仓库或库位查询库存",
    responses=response_example(paginate(inventory_rows(SEED)[:1], PageQuery())),
)
async def list_inventory(query: Annotated[InventoryQuery, Query()]) -> Success[Page[InventoryRow]]:
    records = [
        stock
        for stock in inventory_rows(STATE)
        if contains(stock.partDetail.name, query.partName)
        and (query.partCode is None or stock.partDetail.partCode == query.partCode)
        and (query.warehouseCode is None or stock.warehouseCode == query.warehouseCode)
        and (query.warehouseLocation is None or stock.warehouseLocation == query.warehouseLocation)
    ]
    return paginate(records, query)


@app.get(
    "/api/orders/page",
    tags=["采购订单"],
    summary="分页查询采购订单表头",
    responses=response_example(paginate(SEED.orders[:1], PageQuery())),
)
async def list_purchase_orders(
    query: Annotated[PurchaseOrderQuery, Query()],
) -> Success[Page[PurchaseOrder]]:
    start = query.startDate.isoformat() if query.startDate else ""
    end = query.endDate.isoformat() if query.endDate else "9999-12-31"
    records = [
        order
        for order in STATE.orders
        if contains(order.orderNumber, query.orderNumber)
        and (query.supplierId is None or order.supplierId == query.supplierId)
        and (query.status is None or order.status == query.status)
        and start <= order.orderTime[:10] <= end
    ]
    return paginate(records, query)


@app.get("/api/suppliers/get/{id}", tags=["供应商"], summary="查询供应商详情")
async def get_supplier(id: int) -> Success[Supplier]:
    return Success(data=find_row(STATE.suppliers, id, "供应商"))


@app.post("/api/suppliers/create", tags=["供应商"], summary="创建模拟供应商")
async def create_supplier(body: SupplierCreate) -> Success[Supplier]:
    if any(row.supplierCode == body.supplierCode for row in STATE.suppliers):
        raise HTTPException(409, "供应商编码已存在")
    row = Supplier(id=next_id(STATE.suppliers), **body.model_dump())
    STATE.suppliers.append(row)
    return Success(data=row)


@app.patch("/api/suppliers/update-status/{id}", tags=["供应商"], summary="更新模拟供应商状态")
async def update_supplier_status(id: int, status: int) -> Success[StatusUpdate]:
    row = find_row(STATE.suppliers, id, "供应商")
    if status not in (0, 1):
        raise HTTPException(400, "供应商状态必须为 0 或 1")
    row.status = status
    return Success(data=StatusUpdate(id=id, status=status))


@app.get("/api/parts/get/{id}", tags=["单品"], summary="查询零部件详情")
async def get_part(id: int) -> Success[PartDetail]:
    return Success(data=find_row(STATE.parts, id, "零部件"))


@app.get("/api/parts/supplier/{supplier_id}", tags=["单品"], summary="查询供应商的零部件")
async def parts_by_supplier(supplier_id: int) -> Success[list[Part]]:
    return Success(data=[row for row in STATE.parts if row.supplierId == supplier_id])


@app.post("/api/parts/create", tags=["单品"], summary="创建模拟零部件")
async def create_part(body: PartCreate) -> Success[PartDetail]:
    if any(row.partCode == body.partCode for row in STATE.parts):
        raise HTTPException(409, "零部件编码已存在")
    if body.supplierId is not None:
        find_row(STATE.suppliers, body.supplierId, "供应商")
    row = PartDetail(id=next_id(STATE.parts), **body.model_dump())
    STATE.parts.append(row)
    return Success(data=row)


def prepare_order(body: PurchaseOrderInput, existing: PurchaseOrderDetail | None = None):
    if any(
        row.orderNumber == body.orderNumber and (existing is None or row.id != existing.id)
        for row in STATE.orders
    ):
        raise HTTPException(409, "采购订单编号已存在")
    parts = {row.id: row for row in STATE.parts}
    try:
        supplier_ids = {parts[line.partId].supplierId for line in body.orderDetail}
    except KeyError:
        raise HTTPException(404, "订单明细中的零部件不存在") from None
    if len(supplier_ids) != 1 or None in supplier_ids:
        raise HTTPException(400, "同一采购订单的零部件须关联同一供应商")

    total = sum(Decimal(str(line.unitPrice)) * line.quantity for line in body.orderDetail)
    if body.totalAmount is not None and Decimal(str(body.totalAmount)) != total:
        raise HTTPException(400, "采购订单总额与明细不符")
    return PurchaseOrderDetail(
        id=existing.id if existing else next_id(STATE.orders),
        orderNumber=body.orderNumber,
        supplierId=next(iter(supplier_ids)),
        totalAmount=float(total),
        status=body.status,
        orderTime=existing.orderTime if existing else datetime.now(LOCAL_TIMEZONE).strftime("%Y-%m-%d %H:%M:%S"),
        remark=body.remark,
        orderDetail=body.orderDetail,
    )


@app.post("/api/orders/create", tags=["采购订单"], summary="创建模拟采购订单")
async def create_order(body: PurchaseOrderInput) -> Success[PurchaseOrderDetail]:
    row = prepare_order(body)
    STATE.orders.append(row)
    return Success(data=row)


@app.put("/api/orders/update/{id}", tags=["采购订单"], summary="更新模拟采购订单")
async def update_order(id: int, body: PurchaseOrderInput) -> Success[PurchaseOrderDetail]:
    previous = find_row(STATE.orders, id, "采购订单")
    row = prepare_order(body, existing=previous)
    STATE.orders[STATE.orders.index(previous)] = row
    return Success(data=row)


@app.get("/api/orders/get/{id}", tags=["采购订单"], summary="查询采购订单详情")
async def get_order(id: int) -> Success[PurchaseOrderDetail]:
    return Success(data=find_row(STATE.orders, id, "采购订单"))


def time_bound(value: str | None, *, end: bool) -> str:
    if value is None:
        return "9999-12-31 23:59:59" if end else ""
    try:
        result = datetime.fromisoformat(value)
        if result.tzinfo is not None:
            raise ValueError
        if len(value) == 10 and end:
            result = datetime.combine(result.date(), time(23, 59, 59))
        return result.isoformat(sep=" ", timespec="seconds")
    except ValueError:
        raise HTTPException(400, "日期格式应为 YYYY-MM-DD 或 YYYY-MM-DD HH:mm:ss") from None


@app.get("/api/orders/search-details", tags=["采购订单"], summary="搜索采购订单明细")
async def search_order_details(
    partName: str | None = None, startDate: str | None = None, endDate: str | None = None,
) -> Success[list[OrderLineResult]]:
    start, end = time_bound(startDate, end=False), time_bound(endDate, end=True)
    if start > end:
        raise HTTPException(400, "startDate 不能晚于 endDate")
    parts = {row.id: row for row in STATE.parts}
    suppliers = {row.id: row for row in STATE.suppliers}
    return Success(data=[
        OrderLineResult(
            **line.model_dump(), orderId=order.id, orderNumber=order.orderNumber,
            orderTime=order.orderTime, partDetail=parts[line.partId],
            supplierDetail=OrderSupplierSummary.model_validate(
                suppliers[order.supplierId], from_attributes=True,
            ),
        )
        for order in STATE.orders if start <= order.orderTime <= end
        for line in order.orderDetail if contains(parts[line.partId].name, partName)
    ])


@app.get("/api/orders/statistics", tags=["采购订单"], summary="查询采购统计")
async def order_statistics(query: Annotated[OrderDateQuery, Query()]) -> Success[OrderStatistics]:
    start = query.startDate.isoformat() if query.startDate else ""
    end = query.endDate.isoformat() if query.endDate else "9999-12-31"
    orders = [row for row in STATE.orders if start <= row.orderTime[:10] <= end]
    counts = dict.fromkeys(range(5), 0)
    for row in orders:
        counts[row.status] += 1
    return Success(data=OrderStatistics(
        totalOrders=len(orders), totalAmount=float(sum(Decimal(str(row.totalAmount)) for row in orders)),
        statusCounts=counts,
    ))


@app.patch("/api/orders/update-status/{id}", tags=["采购订单"], summary="更新模拟采购订单状态")
async def update_order_status(id: int, status: int) -> Success[OrderStatusUpdate]:
    row = find_row(STATE.orders, id, "采购订单")
    if status not in range(5):
        raise HTTPException(400, "采购订单状态必须为 0 至 4")
    row.status = status
    return Success(data=OrderStatusUpdate(id=id, status=status, orderNumber=row.orderNumber))


@app.get("/api/inventory/warning", tags=["库存"], summary="查询库存预警")
async def inventory_warning() -> Success[list[InventoryRow]]:
    return Success(data=[row for row in inventory_rows(STATE) if row.currentQuantity < row.safetyStock])


@app.get("/api/inventory/check", tags=["库存"], summary="查询库存盘点汇总")
async def inventory_check() -> Success[InventorySummary]:
    rows = inventory_rows(STATE)
    return Success(data=InventorySummary(
        totalSkuCount=len({row.partId for row in rows}),
        warningCount=sum(row.currentQuantity < row.safetyStock for row in rows),
        totalInventoryValue=float(sum(row.currentQuantity * Decimal(str(row.partDetail.purchasePrice)) for row in rows)),
    ))


def stock_for_part(part_id: int, location: str | None = None) -> InventoryRecord | None:
    matches = [
        row for row in STATE.inventory
        if row.partId == part_id and (location is None or row.warehouseLocation == location)
    ]
    if len(matches) > 1:
        raise HTTPException(409, "零部件有多条库存记录，无法确定目标库位")
    return matches[0] if matches else None


@app.post("/api/inventory/inbound", tags=["库存"], summary="模拟入库")
async def inventory_inbound(
    partId: int, quantity: int, warehouseLocation: str | None = None,
) -> Success[InventoryRecord]:
    if quantity <= 0:
        raise HTTPException(400, "入库数量须大于 0")
    part = find_row(STATE.parts, partId, "零部件")
    row = stock_for_part(partId, warehouseLocation)
    if row is None:
        if not warehouseLocation:
            raise HTTPException(400, "首次入库须指定库位")
        warehouse_codes = {
            warehouse.warehouseCode for warehouse in STATE.warehouses
            if warehouseLocation == warehouse.warehouseCode
            or warehouseLocation.startswith(warehouse.warehouseCode + "-")
        }
        if len(warehouse_codes) != 1:
            raise HTTPException(400, "无法根据库位确定仓库")
        row = InventoryRecord(
            id=next_id(STATE.inventory), partId=partId, currentQuantity=0, reservedQuantity=0,
            orderedQuantity=0, projectedQuantity=0, safetyStock=part.stockWarningValue or 0,
            warehouseCode=next(iter(warehouse_codes)), warehouseLocation=warehouseLocation,
        )
        STATE.inventory.append(row)
    row.currentQuantity += quantity
    row.projectedQuantity += quantity
    return Success(data=row)


@app.post("/api/inventory/outbound", tags=["库存"], summary="模拟出库")
async def inventory_outbound(partId: int, quantity: int) -> Success[InventoryRecord]:
    if quantity <= 0:
        raise HTTPException(400, "出库数量须大于 0")
    row = stock_for_part(partId)
    if row is None or quantity > row.currentQuantity - row.reservedQuantity:
        raise HTTPException(409, "可用库存不足")
    row.currentQuantity -= quantity
    row.projectedQuantity -= quantity
    return Success(data=row)


@app.get("/api/inventory/get/{id}", tags=["库存"], summary="查询单条库存详情")
async def get_inventory(id: int) -> Success[InventoryRow]:
    return Success(data=find_row(inventory_rows(STATE), id, "库存记录"))
