from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import Category, Movement, Product
from schemas import (
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
    DashboardResponse,
    MovementCreate,
    MovementResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)
from services import save_record

router = APIRouter(prefix="/api")


@router.get("/categories", response_model=list[CategoryResponse])
def get_categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.name)).all()


@router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_category(data: CategoryCreate, db: Session = Depends(get_db)):
    category = Category(
        name=data.name.strip(),
        description=data.description.strip(),
    )
    return save_record(db, category)


@router.patch("/categories/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: int,
    data: CategoryUpdate,
    db: Session = Depends(get_db),
):
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")

    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if "name" in changes:
        category.name = changes["name"].strip()
    if "description" in changes:
        category.description = changes["description"].strip()
    return save_record(db, category)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, db: Session = Depends(get_db)):
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    if db.scalar(select(Product.id).where(Product.category_id == category_id).limit(1)):
        raise HTTPException(
            status_code=409,
            detail="Cannot delete a category that still has products",
        )
    db.delete(category)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/products", response_model=list[ProductResponse])
def get_products(db: Session = Depends(get_db)):
    return db.scalars(select(Product).order_by(Product.id)).all()


@router.post(
    "/products",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_product(data: ProductCreate, db: Session = Depends(get_db)):
    if db.get(Category, data.category_id) is None:
        raise HTTPException(status_code=404, detail="Category not found")
    product = Product(
        sku=data.sku.strip(),
        name=data.name.strip(),
        category_id=data.category_id,
        unit_price=data.unit_price,
        available_qty=0,
        reorder_level=data.reorder_level,
    )
    return save_record(db, product)


@router.patch("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    data: ProductUpdate,
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if "category_id" in changes and db.get(Category, changes["category_id"]) is None:
        raise HTTPException(status_code=404, detail="Category not found")
    for field in ("sku", "name"):
        if field in changes:
            changes[field] = changes[field].strip()
    for field, value in changes.items():
        setattr(product, field, value)
    return save_record(db, product)


@router.get("/stock-movements", response_model=list[MovementResponse])
def get_movements(db: Session = Depends(get_db)):
    statement = select(Movement).order_by(Movement.date.desc(), Movement.id.desc())
    return db.scalars(statement).all()


@router.post(
    "/stock-movements",
    response_model=MovementResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_movement(data: MovementCreate, db: Session = Depends(get_db)):
    product = db.scalar(
        select(Product)
        .where(Product.id == data.product_id)
        .with_for_update()
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    if data.type == "OUT" and data.quantity > product.available_qty:
        raise HTTPException(
            status_code=409,
            detail=f"Stock OUT exceeds available quantity ({product.available_qty} units)",
        )

    if data.type == "IN":
        product.available_qty += data.quantity
    else:
        product.available_qty -= data.quantity
    movement = Movement(
        product_id=product.id,
        type=data.type,
        quantity=data.quantity,
        date=data.date,
        remarks=data.remarks.strip(),
    )
    return save_record(db, movement)


@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard(db: Session = Depends(get_db)):
    categories = db.scalars(select(Category)).all()
    products = db.scalars(select(Product)).all()
    movements = db.scalars(
        select(Movement).order_by(Movement.date.desc(), Movement.id.desc())
    ).all()
    category_by_id = {category.id: category.name for category in categories}
    product_by_id = {product.id: product for product in products}

    low_stock = [
        {
            "id": product.id,
            "sku": product.sku,
            "name": product.name,
            "category_id": product.category_id,
            "unit_price": product.unit_price,
            "available_qty": product.available_qty,
            "reorder_level": product.reorder_level,
            "category": category_by_id.get(product.category_id, "Uncategorized"),
            "status": "OUT_OF_STOCK" if product.available_qty <= 0 else "LOW_STOCK",
        }
        for product in products
        if product.available_qty <= product.reorder_level
    ]
    low_stock.sort(key=lambda product: (product["available_qty"], product["id"]))

    monthly_totals: dict[str, dict[str, int | str]] = {}
    category_totals: dict[str, int] = defaultdict(int)
    stock_in_qty = 0
    stock_out_qty = 0
    for movement in movements:
        month = movement.date.strftime("%Y-%m")
        row = monthly_totals.setdefault(
            month,
            {
                "month": month,
                "stock_in": 0,
                "stock_out": 0,
                "label": movement.date.strftime("%b %y"),
            },
        )
        if movement.type == "IN":
            row["stock_in"] += movement.quantity
            stock_in_qty += movement.quantity
        else:
            row["stock_out"] += movement.quantity
            stock_out_qty += movement.quantity

    for product in products:
        name = category_by_id.get(product.category_id, "Uncategorized")
        category_totals[name] += product.available_qty

    recent_movements = [
        {
            "id": movement.id,
            "product_id": movement.product_id,
            "type": movement.type,
            "quantity": movement.quantity,
            "date": movement.date,
            "remarks": movement.remarks,
            "product_name": product_by_id[movement.product_id].name,
        }
        for movement in movements[:6]
        if movement.product_id in product_by_id
    ]

    return {
        "total_products": len(products),
        "total_categories": len(categories),
        "total_stock_units": sum(product.available_qty for product in products),
        "low_stock_products": len(low_stock),
        "stock_in_qty": stock_in_qty,
        "stock_out_qty": stock_out_qty,
        "stock_flow_chart": sorted(
            monthly_totals.values(), key=lambda row: row["month"]
        ),
        "category_chart": [
            {"category": category, "units": units}
            for category, units in sorted(
                category_totals.items(), key=lambda item: (-item[1], item[0])
            )
        ],
        "low_stock_list": low_stock,
        "recent_movements": recent_movements,
    }
