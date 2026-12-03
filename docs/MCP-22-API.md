# 22 个 MCP 工具接口与模拟数据

单个 MCP Server 连接本地模拟服务并注册下述 22 个工具，包含 14 个查询和 8 个模拟写入。主 Agent 的模拟写入经用户批准后执行，子 Agent 仅使用查询工具。HTTP 字段契约见 [mock-erp.openapi.json](mock-erp.openapi.json)。

示例从附录的初始数据开始。写入会更新本次运行的模拟数据，重启模拟服务恢复初始值。`order_create` 和 `order_update` 的 MCP 入参 `order_data` 是 JSON 字符串，HTTP 请求体为解码后的 JSON 对象。

## 目录

- [供应商](#供应商)（4 个）
- [零部件](#零部件)（4 个）
- [采购订单](#采购订单)（7 个）
- [库存](#库存)（6 个）
- [仓库](#仓库)（1 个）
- [共享模拟数据](#共享模拟数据)

## 供应商

### 01 · 分页查询供应商

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `supplier_page` |
| 模拟接口 | `GET /api/suppliers/page` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `current` | `current` | Query | integer | 否 | `1` |
| `size` | `size` | Query | integer | 否 | `10` |
| `name` | `name` | Query | string（名称模糊匹配） | 否 | `null` |
| `supplier_code` | `supplierCode` | Query | string（编码精确匹配） | 否 | `null` |
| `status` | `status` | Query | integer | 否 | `null` |
| `credit_rating` | `creditRating` | Query | string | 否 | `null` |

**MCP 入参示例**

```json
{
  "current": 1,
  "size": 10,
  "name": "华东",
  "supplier_code": "SUP-201",
  "status": 1,
  "credit_rating": "A"
}
```

**HTTP 请求示例**

```http
GET /api/suppliers/page?current=1&size=10&name=%E5%8D%8E%E4%B8%9C&supplierCode=SUP-201&status=1&creditRating=A
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "records": [
      {
        "id": 201,
        "supplierCode": "SUP-201",
        "name": "华东精密零部件有限公司",
        "status": 1,
        "creditRating": "A"
      }
    ],
    "total": 1,
    "current": 1,
    "size": 10,
    "pages": 1
  }
}
```

**筛选无结果 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "records": [],
    "total": 0,
    "current": 1,
    "size": 10,
    "pages": 0
  }
}
```

### 02 · 查询供应商详情

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `supplier_get` |
| 模拟接口 | `GET /api/suppliers/get/{id}` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `id` | `id` | Path | integer | 是 | — |

**MCP 入参示例**

```json
{
  "id": 201
}
```

**HTTP 请求示例**

```http
GET /api/suppliers/get/201
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 201,
    "supplierCode": "SUP-201",
    "name": "华东精密零部件有限公司",
    "contactPerson": "王某",
    "phone": null,
    "email": "purchasing@example.test",
    "address": "上海市",
    "creditRating": "A",
    "status": 1
  }
}
```

**供应商 ID 不存在 · HTTP 404**

```json
{
  "code": 404,
  "message": "供应商不存在",
  "data": null
}
```

### 03 · 创建供应商

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `supplier_create` |
| 模拟接口 | `POST /api/suppliers/create` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `supplier_code` | `supplierCode` | Body | string | 是 | — |
| `name` | `name` | Body | string | 是 | — |
| `contact_person` | `contactPerson` | Body | string | 否 | `null` |
| `phone` | `phone` | Body | string | 否 | `null` |
| `email` | `email` | Body | string | 否 | `null` |
| `address` | `address` | Body | string | 否 | `null` |
| `credit_rating` | `creditRating` | Body | string | 否 | `null` |
| `status` | `status` | Body | integer | 否 | `1` |

**MCP 入参示例**

```json
{
  "supplier_code": "SUP-203",
  "name": "华北精工配件有限公司",
  "address": "天津市",
  "credit_rating": "B"
}
```

**HTTP 请求示例**

```http
POST /api/suppliers/create
```

```json
{
  "supplierCode": "SUP-203",
  "name": "华北精工配件有限公司",
  "address": "天津市",
  "creditRating": "B",
  "status": 1
}
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 203,
    "supplierCode": "SUP-203",
    "name": "华北精工配件有限公司",
    "contactPerson": null,
    "phone": null,
    "email": null,
    "address": "天津市",
    "creditRating": "B",
    "status": 1
  }
}
```

**供应商编码重复 · HTTP 409**

```json
{
  "code": 409,
  "message": "供应商编码已存在",
  "data": null
}
```

### 04 · 更新供应商合作状态

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `supplier_update_status` |
| 模拟接口 | `PATCH /api/suppliers/update-status/{id}` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `id` | `id` | Path | integer | 是 | — |
| `status` | `status` | Query | integer (`0` / `1`) | 是 | — |

**MCP 入参示例**

```json
{
  "id": 201,
  "status": 0
}
```

**HTTP 请求示例**

```http
PATCH /api/suppliers/update-status/201?status=0
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 201,
    "status": 0
  }
}
```

**供应商 ID 不存在 · HTTP 404**

```json
{
  "code": 404,
  "message": "供应商不存在",
  "data": null
}
```

## 零部件

### 05 · 查询零部件详情

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `part_query` |
| 模拟接口 | `GET /api/parts/get/{id}` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `id` | `id` | Path | integer | 是 | — |

**MCP 入参示例**

```json
{
  "id": 301
}
```

**HTTP 请求示例**

```http
GET /api/parts/get/301
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 301,
    "partCode": "PART-301",
    "name": "铱金火花塞",
    "model": "IR-8",
    "specification": "M10×1.0",
    "unit": "件",
    "purchasePrice": 25.5,
    "suggestedRetailPrice": 39.9,
    "stockWarningValue": 20,
    "supplierId": 201,
    "category": "发动机系统",
    "description": "模拟商品"
  }
}
```

**零部件 ID 不存在 · HTTP 404**

```json
{
  "code": 404,
  "message": "零部件不存在",
  "data": null
}
```

### 06 · 按供应商查询零部件

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `part_by_supplier` |
| 模拟接口 | `GET /api/parts/supplier/{supplier_id}` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `supplier_id` | `supplier_id` | Path | integer | 是 | — |

**MCP 入参示例**

```json
{
  "supplier_id": 201
}
```

**HTTP 请求示例**

```http
GET /api/parts/supplier/201
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": [
    {
      "id": 301,
      "partCode": "PART-301",
      "name": "铱金火花塞",
      "unit": "件",
      "purchasePrice": 25.5,
      "supplierId": 201,
      "category": "发动机系统"
    }
  ]
}
```

**供应商暂无匹配零部件 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": []
}
```

### 07 · 分页查询零部件

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `part_page` |
| 模拟接口 | `GET /api/parts/page` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `current` | `current` | Query | integer | 否 | `1` |
| `size` | `size` | Query | integer | 否 | `10` |
| `name` | `name` | Query | string（名称模糊匹配） | 否 | `null` |
| `part_code` | `partCode` | Query | string（编码精确匹配） | 否 | `null` |
| `category` | `category` | Query | string | 否 | `null` |
| `supplier_id` | `supplierId` | Query | integer | 否 | `null` |

**MCP 入参示例**

```json
{
  "current": 1,
  "size": 10,
  "name": "火花塞",
  "part_code": "PART-301",
  "category": "发动机系统",
  "supplier_id": 201
}
```

**HTTP 请求示例**

```http
GET /api/parts/page?current=1&size=10&name=%E7%81%AB%E8%8A%B1%E5%A1%9E&partCode=PART-301&category=%E5%8F%91%E5%8A%A8%E6%9C%BA%E7%B3%BB%E7%BB%9F&supplierId=201
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "records": [
      {
        "id": 301,
        "partCode": "PART-301",
        "name": "铱金火花塞",
        "unit": "件",
        "purchasePrice": 25.5,
        "category": "发动机系统",
        "supplierId": 201
      }
    ],
    "total": 1,
    "current": 1,
    "size": 10,
    "pages": 1
  }
}
```

**筛选无结果 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "records": [],
    "total": 0,
    "current": 1,
    "size": 10,
    "pages": 0
  }
}
```

### 08 · 创建零部件

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `part_create` |
| 模拟接口 | `POST /api/parts/create` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `part_code` | `partCode` | Body | string | 是 | — |
| `name` | `name` | Body | string | 是 | — |
| `purchase_price` | `purchasePrice` | Body | number (≥ 0) | 是 | — |
| `model` | `model` | Body | string | 否 | `null` |
| `specification` | `specification` | Body | string | 否 | `null` |
| `unit` | `unit` | Body | string | 否 | `null` |
| `suggested_retail_price` | `suggestedRetailPrice` | Body | number | 否 | `null` |
| `stock_warning_value` | `stockWarningValue` | Body | integer | 否 | `null` |
| `supplier_id` | `supplierId` | Body | integer | 否 | `null` |
| `category` | `category` | Body | string | 否 | `null` |
| `description` | `description` | Body | string | 否 | `null` |

**MCP 入参示例**

```json
{
  "part_code": "PART-303",
  "name": "机油滤芯",
  "purchase_price": 12.5,
  "model": "OF-10",
  "unit": "件",
  "stock_warning_value": 10,
  "supplier_id": 201,
  "category": "发动机系统"
}
```

**HTTP 请求示例**

```http
POST /api/parts/create
```

```json
{
  "partCode": "PART-303",
  "name": "机油滤芯",
  "purchasePrice": 12.5,
  "model": "OF-10",
  "unit": "件",
  "stockWarningValue": 10,
  "supplierId": 201,
  "category": "发动机系统"
}
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 303,
    "partCode": "PART-303",
    "name": "机油滤芯",
    "model": "OF-10",
    "specification": null,
    "unit": "件",
    "purchasePrice": 12.5,
    "suggestedRetailPrice": null,
    "stockWarningValue": 10,
    "supplierId": 201,
    "category": "发动机系统",
    "description": null
  }
}
```

**零部件编码重复 · HTTP 409**

```json
{
  "code": 409,
  "message": "零部件编码已存在",
  "data": null
}
```

## 采购订单

### 09 · 创建采购订单

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `order_create` |
| 模拟接口 | `POST /api/orders/create` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `order_data` | — | MCP | string（JSON 对象序列化） | 是 | — |

**HTTP 请求体字段**

| 字段 | 类型 | 必填 | 模拟默认值 |
|---|---|---|---|
| `orderNumber` | string | 是 | — |
| `totalAmount` | number | 否 | 按明细计算 |
| `status` | integer (`0`～`4`) | 否 | `0` |
| `remark` | string | 否 | `null` |
| `orderDetail` | array | 是 | — |
| `orderDetail[].partId` | integer | 是 | — |
| `orderDetail[].quantity` | integer (≥ 1) | 是 | — |
| `orderDetail[].unitPrice` | number | 是 | — |
| `orderDetail[].remark` | string | 否 | `null` |

**MCP 入参示例**

```json
{
  "order_data": "{\"orderNumber\":\"PO20261128001\",\"totalAmount\":127.5,\"status\":0,\"remark\":\"追加采购火花塞\",\"orderDetail\":[{\"partId\":301,\"quantity\":5,\"unitPrice\":25.5,\"remark\":null}]}"
}
```

**HTTP 请求示例**

```http
POST /api/orders/create
```

```json
{
  "orderNumber": "PO20261128001",
  "totalAmount": 127.5,
  "status": 0,
  "remark": "追加采购火花塞",
  "orderDetail": [
    {
      "partId": 301,
      "quantity": 5,
      "unitPrice": 25.5,
      "remark": null
    }
  ]
}
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 703,
    "orderNumber": "PO20261128001",
    "totalAmount": 127.5,
    "status": 0,
    "remark": "追加采购火花塞",
    "orderDetail": [
      {
        "partId": 301,
        "quantity": 5,
        "unitPrice": 25.5,
        "remark": null
      }
    ],
    "orderTime": "2026-11-28 09:00:00"
  }
}
```

**采购订单编号重复 · HTTP 409**

```json
{
  "code": 409,
  "message": "采购订单编号已存在",
  "data": null
}
```

**`order_data` 内的 JSON 无法解析 · MCP 工具返回业务码 400**

```json
{
  "code": 400,
  "message": "JSON解析失败: Expecting value: line 1 column 1 (char 0)",
  "data": null
}
```

### 10 · 更新采购订单

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `order_update` |
| 模拟接口 | `PUT /api/orders/update/{id}` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `id` | `id` | Path | integer | 是 | — |
| `order_data` | — | MCP | string（JSON 对象序列化） | 是 | — |

**HTTP 请求体字段**

| 字段 | 类型 | 必填 | 模拟默认值 |
|---|---|---|---|
| `orderNumber` | string | 是 | — |
| `totalAmount` | number | 否 | 按明细计算 |
| `status` | integer (`0`～`4`) | 否 | `0` |
| `remark` | string | 否 | `null` |
| `orderDetail` | array | 是 | — |
| `orderDetail[].partId` | integer | 是 | — |
| `orderDetail[].quantity` | integer (≥ 1) | 是 | — |
| `orderDetail[].unitPrice` | number | 是 | — |
| `orderDetail[].remark` | string | 否 | `null` |

**MCP 入参示例**

```json
{
  "id": 701,
  "order_data": "{\"orderNumber\":\"PO20261120001\",\"totalAmount\":306,\"status\":0,\"remark\":\"数量改为 12 件\",\"orderDetail\":[{\"partId\":301,\"quantity\":12,\"unitPrice\":25.5,\"remark\":null}]}"
}
```

**HTTP 请求示例**

```http
PUT /api/orders/update/701
```

```json
{
  "orderNumber": "PO20261120001",
  "totalAmount": 306,
  "status": 0,
  "remark": "数量改为 12 件",
  "orderDetail": [
    {
      "partId": 301,
      "quantity": 12,
      "unitPrice": 25.5,
      "remark": null
    }
  ]
}
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 701,
    "orderNumber": "PO20261120001",
    "totalAmount": 306,
    "status": 0,
    "orderTime": "2026-11-20 10:30:00",
    "remark": "数量改为 12 件",
    "orderDetail": [
      {
        "partId": 301,
        "quantity": 12,
        "unitPrice": 25.5,
        "remark": null
      }
    ]
  }
}
```

**采购订单 ID 不存在 · HTTP 404**

```json
{
  "code": 404,
  "message": "采购订单不存在",
  "data": null
}
```

**`order_data` 内的 JSON 无法解析 · MCP 工具返回业务码 400**

```json
{
  "code": 400,
  "message": "JSON解析失败: Expecting value: line 1 column 1 (char 0)",
  "data": null
}
```

### 11 · 分页查询采购订单

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `order_page` |
| 模拟接口 | `GET /api/orders/page` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `current` | `current` | Query | integer | 否 | `1` |
| `size` | `size` | Query | integer | 否 | `10` |
| `order_number` | `orderNumber` | Query | string（订单号模糊匹配） | 否 | `null` |
| `supplier_id` | `supplierId` | Query | integer（大于 0） | 否 | `null` |
| `status` | `status` | Query | integer (`0`～`4`) | 否 | `null` |
| `start_date` | `startDate` | Query | string (`yyyy-MM-dd`) | 否 | `null` |
| `end_date` | `endDate` | Query | string (`yyyy-MM-dd`) | 否 | `null` |

**MCP 入参示例**

```json
{
  "current": 1,
  "size": 10,
  "order_number": "PO202611",
  "supplier_id": 201,
  "status": 0,
  "start_date": "2026-11-01",
  "end_date": "2026-11-30"
}
```

**HTTP 请求示例**

```http
GET /api/orders/page?current=1&size=10&orderNumber=PO202611&supplierId=201&status=0&startDate=2026-11-01&endDate=2026-11-30
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "records": [
      {
        "id": 701,
        "orderNumber": "PO20261120001",
        "supplierId": 201,
        "totalAmount": 255.0,
        "status": 0,
        "orderTime": "2026-11-20 10:30:00",
        "remark": "11 月常规补货"
      }
    ],
    "total": 1,
    "current": 1,
    "size": 10,
    "pages": 1
  }
}
```

**筛选无结果 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "records": [],
    "total": 0,
    "current": 1,
    "size": 10,
    "pages": 0
  }
}
```

### 12 · 查询采购订单详情

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `order_get` |
| 模拟接口 | `GET /api/orders/get/{id}` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `id` | `id` | Path | integer | 是 | — |

**MCP 入参示例**

```json
{
  "id": 701
}
```

**HTTP 请求示例**

```http
GET /api/orders/get/701
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 701,
    "orderNumber": "PO20261120001",
    "totalAmount": 255,
    "status": 0,
    "orderTime": "2026-11-20 10:30:00",
    "remark": "11 月常规补货",
    "orderDetail": [
      {
        "partId": 301,
        "quantity": 10,
        "unitPrice": 25.5,
        "remark": null
      }
    ]
  }
}
```

**采购订单 ID 不存在 · HTTP 404**

```json
{
  "code": 404,
  "message": "采购订单不存在",
  "data": null
}
```

### 13 · 搜索采购订单明细

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `order_search_details` |
| 模拟接口 | `GET /api/orders/search-details` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `part_name` | `partName` | Query | string | 否 | `null` |
| `start_date` | `startDate` | Query | string (`yyyy-MM-dd` 或 `yyyy-MM-dd HH:mm:ss`) | 否 | `null` |
| `end_date` | `endDate` | Query | string (`yyyy-MM-dd` 或 `yyyy-MM-dd HH:mm:ss`) | 否 | `null` |

**MCP 入参示例**

```json
{
  "part_name": "火花塞",
  "start_date": "2026-11-01 00:00:00",
  "end_date": "2026-11-30 23:59:59"
}
```

**HTTP 请求示例**

```http
GET /api/orders/search-details?partName=%E7%81%AB%E8%8A%B1%E5%A1%9E&startDate=2026-11-01%2000%3A00%3A00&endDate=2026-11-30%2023%3A59%3A59
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": [
    {
      "orderId": 701,
      "orderNumber": "PO20261120001",
      "orderTime": "2026-11-20 10:30:00",
      "partId": 301,
      "quantity": 10,
      "unitPrice": 25.5,
      "remark": null,
      "partDetail": {
        "id": 301,
        "partCode": "PART-301",
        "name": "铱金火花塞",
        "unit": "件",
        "purchasePrice": 25.5,
        "category": "发动机系统"
      },
      "supplierDetail": {
        "id": 201,
        "supplierCode": "SUP-201",
        "name": "华东精密零部件有限公司"
      }
    }
  ]
}
```

**未匹配到订单行 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": []
}
```

### 14 · 查询采购统计

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `order_statistics` |
| 模拟接口 | `GET /api/orders/statistics` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `start_date` | `startDate` | Query | string (`yyyy-MM-dd`) | 否 | `null` |
| `end_date` | `endDate` | Query | string (`yyyy-MM-dd`) | 否 | `null` |

**MCP 入参示例**

```json
{
  "start_date": "2026-11-01",
  "end_date": "2026-11-30"
}
```

**HTTP 请求示例**

```http
GET /api/orders/statistics?startDate=2026-11-01&endDate=2026-11-30
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "totalOrders": 2,
    "totalAmount": 615,
    "statusCounts": {
      "0": 1,
      "1": 0,
      "2": 0,
      "3": 0,
      "4": 1
    }
  }
}
```

**日期范围内无采购订单 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "totalOrders": 0,
    "totalAmount": 0,
    "statusCounts": {
      "0": 0,
      "1": 0,
      "2": 0,
      "3": 0,
      "4": 0
    }
  }
}
```

### 15 · 更新采购订单状态

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `order_update_status` |
| 模拟接口 | `PATCH /api/orders/update-status/{id}` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `id` | `id` | Path | integer | 是 | — |
| `status` | `status` | Query | integer (`0`～`4`) | 是 | — |

**MCP 入参示例**

```json
{
  "id": 701,
  "status": 1
}
```

**HTTP 请求示例**

```http
PATCH /api/orders/update-status/701?status=1
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 701,
    "orderNumber": "PO20261120001",
    "status": 1
  }
}
```

**状态取值超出 `0`～`4` · HTTP 400**

```json
{
  "code": 400,
  "message": "采购订单状态无效",
  "data": null
}
```

## 库存

### 16 · 查询库存预警

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `inventory_warning` |
| 模拟接口 | `GET /api/inventory/warning` |

#### 输入

无参数。

**MCP 入参示例**

```json
{}
```

**HTTP 请求示例**

```http
GET /api/inventory/warning
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": [
    {
      "id": 401,
      "partId": 301,
      "currentQuantity": 12,
      "safetyStock": 20,
      "warehouseLocation": "SH-A01",
      "partDetail": {
        "id": 301,
        "partCode": "PART-301",
        "name": "铱金火花塞",
        "unit": "件",
        "purchasePrice": 25.5,
        "category": "发动机系统"
      }
    }
  ]
}
```

**所有库存均达到或高于安全库存 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": []
}
```

### 17 · 分页查询库存

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `inventory_page` |
| 模拟接口 | `GET /api/inventory/page` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `current` | `current` | Query | integer | 否 | `1` |
| `size` | `size` | Query | integer | 否 | `10` |
| `part_name` | `partName` | Query | string（名称模糊匹配） | 否 | `null` |
| `part_code` | `partCode` | Query | string（单品编码精确匹配） | 否 | `null` |
| `warehouse_code` | `warehouseCode` | Query | string（仓库编码精确匹配） | 否 | `null` |
| `warehouse_location` | `warehouseLocation` | Query | string（库位编码精确匹配） | 否 | `null` |

**MCP 入参示例**

```json
{
  "current": 1,
  "size": 10,
  "part_code": "PART-301",
  "warehouse_code": "SH"
}
```

**HTTP 请求示例**

```http
GET /api/inventory/page?current=1&size=10&partCode=PART-301&warehouseCode=SH
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "records": [
      {
        "id": 401,
        "partId": 301,
        "currentQuantity": 12,
        "reservedQuantity": 2,
        "orderedQuantity": 0,
        "projectedQuantity": 10,
        "safetyStock": 20,
        "warehouseCode": "SH",
        "warehouseLocation": "SH-A01",
        "partDetail": {
          "id": 301,
          "partCode": "PART-301",
          "name": "铱金火花塞",
          "unit": "件",
          "purchasePrice": 25.5,
          "category": "发动机系统"
        }
      }
    ],
    "total": 1,
    "current": 1,
    "size": 10,
    "pages": 1
  }
}
```

**筛选无结果 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "records": [],
    "total": 0,
    "current": 1,
    "size": 10,
    "pages": 0
  }
}
```

### 18 · 查询库存盘点汇总

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `inventory_check` |
| 模拟接口 | `GET /api/inventory/check` |

#### 输入

无参数。

**MCP 入参示例**

```json
{}
```

**HTTP 请求示例**

```http
GET /api/inventory/check
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "totalSkuCount": 2,
    "warningCount": 1,
    "totalInventoryValue": 936
  }
}
```

**没有库存记录 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "totalSkuCount": 0,
    "warningCount": 0,
    "totalInventoryValue": 0
  }
}
```

### 19 · 库存入库

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `inventory_inbound` |
| 模拟接口 | `POST /api/inventory/inbound` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `part_id` | `partId` | Query | integer | 是 | — |
| `quantity` | `quantity` | Query | integer (> 0) | 是 | — |
| `warehouse_location` | `warehouseLocation` | Query | string | 否 | `null` |

**MCP 入参示例**

```json
{
  "part_id": 301,
  "quantity": 10,
  "warehouse_location": "SH-A01"
}
```

**HTTP 请求示例**

```http
POST /api/inventory/inbound?partId=301&quantity=10&warehouseLocation=SH-A01
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 401,
    "partId": 301,
    "currentQuantity": 22,
    "safetyStock": 20,
    "warehouseLocation": "SH-A01"
  }
}
```

**入库数量为零或负数 · HTTP 400**

```json
{
  "code": 400,
  "message": "入库数量必须大于 0",
  "data": null
}
```

### 20 · 库存出库

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `inventory_outbound` |
| 模拟接口 | `POST /api/inventory/outbound` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `part_id` | `partId` | Query | integer | 是 | — |
| `quantity` | `quantity` | Query | integer (> 0) | 是 | — |

**MCP 入参示例**

```json
{
  "part_id": 301,
  "quantity": 5
}
```

**HTTP 请求示例**

```http
POST /api/inventory/outbound?partId=301&quantity=5
```

出库样例使用该零部件在附录中的唯一库存记录。

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 401,
    "partId": 301,
    "currentQuantity": 7,
    "safetyStock": 20,
    "warehouseLocation": "SH-A01"
  }
}
```

**出库数量大于该零部件当前库存 · HTTP 409**

```json
{
  "code": 409,
  "message": "可出库库存不足",
  "data": null
}
```

### 21 · 查询单条库存详情

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `inventory_get` |
| 模拟接口 | `GET /api/inventory/get/{id}` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `id` | `id` | Path | integer | 是 | — |

**MCP 入参示例**

```json
{
  "id": 401
}
```

**HTTP 请求示例**

```http
GET /api/inventory/get/401
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 401,
    "partId": 301,
    "currentQuantity": 12,
    "safetyStock": 20,
    "warehouseLocation": "SH-A01",
    "partDetail": {
      "id": 301,
      "partCode": "PART-301",
      "name": "铱金火花塞",
      "unit": "件",
      "purchasePrice": 25.5,
      "category": "发动机系统"
    }
  }
}
```

**库存记录 ID 不存在 · HTTP 404**

```json
{
  "code": 404,
  "message": "库存记录不存在",
  "data": null
}
```

## 仓库

### 22 · 查询仓库

#### 接口概览

| 项目 | 内容 |
|---|---|
| MCP 工具名 | `warehouse_list` |
| 模拟接口 | `GET /api/warehouses` |

#### 输入

| MCP 参数 | HTTP 参数 | 位置 | 类型 | 必填 | 默认值 |
|---|---|---|---|---|---|
| `warehouse_code` | `warehouseCode` | Query | string（仓库编码精确匹配） | 否 | `null` |

省略 `warehouse_code` 时返回全部仓库，可用返回的仓库编码筛选库存。指定的编码无匹配时返回空列表。

**MCP 入参示例**

```json
{
  "warehouse_code": "SH"
}
```

**HTTP 请求示例**

```http
GET /api/warehouses?warehouseCode=SH
```

#### 输出（模拟 JSON）

**成功 · HTTP 200**

```json
{
  "code": 200,
  "message": "success",
  "data": [
    {
      "warehouseCode": "SH",
      "name": "上海仓",
      "company": "供应链样例公司"
    }
  ]
}
```

## 共享模拟数据

[fixtures.json](../src/mock_erp/fixtures.json) 是模拟服务的初始数据来源，包含供应商、零部件、仓库、库存和采购订单。
