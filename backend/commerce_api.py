from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend import commerce_service
from backend.auth_api import get_current_user
from backend.db import get_db
from backend.models import Order, User

router = APIRouter(prefix="/api", tags=["commerce"])


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str


@router.get("/restaurants")
async def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: float | None = None,
    min_rating: float | None = None,
    open_only: bool = True,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items = await commerce_service.search_restaurants(
        db=db,
        user=user,
        city=city,
        cuisine=cuisine,
        veg_only=veg_only,
        jain_only=jain_only,
        max_price=max_price,
        min_rating=min_rating,
        open_only=open_only,
    )
    return {"restaurants": items}


@router.get("/restaurants/{restaurant_id}/menu")
async def restaurant_menu(
    restaurant_id: str,
    max_price: float | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await commerce_service.get_menu(
            db=db,
            user=user,
            restaurant_id=restaurant_id,
            max_price=max_price,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/cart")
async def get_cart(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await commerce_service.view_cart(db=db, user=user)


@router.post("/cart/items")
async def add_cart_item(
    req: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await commerce_service.add_to_cart(
            db=db,
            user=user,
            dish_id=req.dish_id,
            quantity=req.quantity,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/orders/preview")
async def preview_order_endpoint(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await commerce_service.preview_order(db=db, user=user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/orders")
async def place_order_endpoint(
    req: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await commerce_service.place_order(
            db=db,
            user=user,
            confirmation_id=req.confirmation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/orders")
async def list_orders(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Order)
            .where(Order.user_id == user.id)
            .order_by(Order.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    orders = []
    for o in rows:
        orders.append(await commerce_service.track_order(db=db, user=user, order_id=o.id))
    return {"orders": orders}


@router.get("/orders/{order_id}")
async def track_order_endpoint(
    order_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await commerce_service.track_order(db=db, user=user, order_id=order_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/orders/{order_id}/cancel")
async def cancel_order_endpoint(
    order_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await commerce_service.cancel_order(db=db, user=user, order_id=order_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))