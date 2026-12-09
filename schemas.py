from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class APIModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        from_attributes=True,
        populate_by_name=True,
        str_strip_whitespace=True,
    )


class CategoryCreate(APIModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=2000)


class CategoryUpdate(APIModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)


class CategoryResponse(CategoryCreate):
    id: int


class ProductCreate(APIModel):
    sku: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=150)
    category_id: int = Field(gt=0)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    reorder_level: int = Field(ge=0)


class ProductUpdate(APIModel):
    sku: str | None = Field(default=None, min_length=1, max_length=80)
    name: str | None = Field(default=None, min_length=1, max_length=150)
    category_id: int | None = Field(default=None, gt=0)
    unit_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    reorder_level: int | None = Field(default=None, ge=0)


class ProductResponse(ProductCreate):
    id: int
    available_qty: int


class MovementCreate(APIModel):
    product_id: int = Field(gt=0)
    type: Literal["IN", "OUT"]
    quantity: int = Field(gt=0)
    date: date
    remarks: str = Field(default="", max_length=2000)


class MovementResponse(MovementCreate):
    id: int


class LowStockProduct(ProductResponse):
    category: str
    status: Literal["OUT_OF_STOCK", "LOW_STOCK"]


class RecentMovement(MovementResponse):
    product_name: str


class StockFlowPoint(APIModel):
    month: str
    stock_in: int
    stock_out: int
    label: str


class CategoryPoint(BaseModel):
    category: str
    units: int


class DashboardResponse(BaseModel):
    total_products: int
    total_categories: int
    total_stock_units: int
    low_stock_products: int
    stock_in_qty: int
    stock_out_qty: int
    stock_flow_chart: list[StockFlowPoint]
    category_chart: list[CategoryPoint]
    low_stock_list: list[LowStockProduct]
    recent_movements: list[RecentMovement]

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
