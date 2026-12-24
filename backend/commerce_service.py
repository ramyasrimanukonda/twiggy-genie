import hashlib
import json
import math
import uuid
from datetime import datetime, timedelta
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.guardrails import (
    normalize_allergens,
    requires_high_value_confirmation,
    sanitize_restaurant_description,
    validate_dish_for_user,
)
from backend.models import CartItem, Dish, Order, OrderConfirmation, Restaurant, User

ORDER_LIFECYCLE = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]


def _travel_minutes(lat1: float, lng1: float, lat2: float, lng2: float) -> tuple[float, int]:
    r_km = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    dist_km = 2 * r_km * math.asin(math.sqrt(min(1.0, a)))
    travel_mins = max(5, int(round((dist_km / 20.0) * 60)) + 5)
    return round(dist_km, 2), travel_mins


def _cart_hash(user_id: str, items: list[dict]) -> str:
    payload = json.dumps(
        {"user_id": user_id, "items": sorted(items, key=lambda x: x["dish_id"])},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def search_restaurants(
    db: AsyncSession,
    user: User,
    city: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: float | None = None,
    min_rating: float | None = None,
    open_only: bool = True,
) -> list[dict]:
    target_city = (city or user.city or "").strip()
    stmt = select(Restaurant)
    if target_city:
        stmt = stmt.where(Restaurant.city.ilike(f"%{target_city}%"))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= float(min_rating))
    if open_only:
        stmt = stmt.where(Restaurant.is_open.is_(True))

    restaurants = (await db.execute(stmt)).scalars().all()
    results: list[dict] = []

    for r in restaurants:
        dishes = (
            await db.execute(select(Dish).where(Dish.restaurant_id == r.id))
        ).scalars().all()

        eligible_dishes = []
        for d in dishes:
            ok, _ = validate_dish_for_user(
                user.diet, user.allergens, d.veg_type, d.jain_friendly, d.allergens
            )
            if not ok:
                continue
            if veg_only and d.veg_type != "veg":
                continue
            if jain_only and not d.jain_friendly:
                continue
            if max_price is not None and d.price > float(max_price):
                continue
            eligible_dishes.append(d)

        if (veg_only or jain_only or max_price is not None) and not eligible_dishes:
            continue

        dist_km, travel_mins = _travel_minutes(user.lat, user.lng, r.lat, r.lng)
        avg_prep = (
            int(round(sum(d.prep_minutes for d in eligible_dishes) / len(eligible_dishes)))
            if eligible_dishes
            else 20
        )
        results.append(
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "rating": r.rating,
                "is_open": r.is_open,
                "price_band": r.price_band,
                "distance_km": dist_km,
                "estimated_eta_minutes": avg_prep + travel_mins,
                "matching_dishes_count": len(eligible_dishes),
                "description": sanitize_restaurant_description(r.description),
            }
        )

    results.sort(key=lambda x: (-x["rating"], x["estimated_eta_minutes"]))
    return results[:20]


async def get_menu(
    db: AsyncSession,
    user: User,
    restaurant_id: str,
    max_price: float | None = None,
) -> dict:
    r = (
        await db.execute(select(Restaurant).where(Restaurant.id == restaurant_id))
    ).scalar_one_or_none()
    if not r:
        raise ValueError(f"Restaurant '{restaurant_id}' not found")

    dist_km, travel_mins = _travel_minutes(user.lat, user.lng, r.lat, r.lng)
    dishes = (
        await db.execute(select(Dish).where(Dish.restaurant_id == r.id))
    ).scalars().all()

    menu_items = []
    for d in dishes:
        if max_price is not None and d.price > float(max_price):
            continue
        allowed, reasons = validate_dish_for_user(
            user.diet, user.allergens, d.veg_type, d.jain_friendly, d.allergens
        )
        menu_items.append(
            {
                "id": d.id,
                "name": d.name,
                "veg_type": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "spice_level": d.spice_level,
                "allergens": d.allergens,
                "price": d.price,
                "prep_minutes": d.prep_minutes,
                "estimated_eta_minutes": d.prep_minutes + travel_mins,
                "rating": d.rating,
                "is_allowed_for_user": allowed,
                "guardrail_reasons": reasons,
            }
        )

    return {
        "restaurant": {
            "id": r.id,
            "name": r.name,
            "city": r.city,
            "cuisine": r.cuisine,
            "rating": r.rating,
            "is_open": r.is_open,
            "distance_km": dist_km,
            "description": sanitize_restaurant_description(r.description),
        },
        "dishes": menu_items,
    }


async def add_to_cart(
    db: AsyncSession,
    user: User,
    dish_id: str,
    quantity: int = 1,
) -> dict:
    if quantity < 1:
        raise ValueError("Quantity must be at least 1")

    dish = (await db.execute(select(Dish).where(Dish.id == dish_id))).scalar_one_or_none()
    if not dish:
        raise ValueError(f"Dish '{dish_id}' not found")

    restaurant = (
        await db.execute(select(Restaurant).where(Restaurant.id == dish.restaurant_id))
    ).scalar_one_or_none()
    if not restaurant or not restaurant.is_open:
        raise ValueError(f"Restaurant '{dish.restaurant_id}' is closed and cannot accept orders")

    allowed, reasons = validate_dish_for_user(
        user.diet, user.allergens, dish.veg_type, dish.jain_friendly, dish.allergens
    )
    if not allowed:
        raise ValueError(f"Blocked by guardrails: {'; '.join(reasons)}")

    existing_items = (
        await db.execute(select(CartItem).where(CartItem.user_id == user.id))
    ).scalars().all()
    if existing_items and any(it.restaurant_id != dish.restaurant_id for it in existing_items):
        raise ValueError("Cart already contains items from another restaurant. Clear cart first.")

    target = next((it for it in existing_items if it.dish_id == dish.id), None)
    if target:
        target.quantity += int(quantity)
    else:
        db.add(
            CartItem(
                user_id=user.id,
                restaurant_id=dish.restaurant_id,
                dish_id=dish.id,
                quantity=int(quantity),
            )
        )
    await db.commit()
    return await view_cart(db, user)


async def view_cart(db: AsyncSession, user: User) -> dict:
    rows = (
        await db.execute(select(CartItem).where(CartItem.user_id == user.id))
    ).scalars().all()
    if not rows:
        return {
            "restaurant_id": None,
            "items": [],
            "subtotal": 0.0,
            "budget": user.budget,
            "within_budget": True,
            "cart_hash": _cart_hash(user.id, []),
        }

    items = []
    subtotal = 0.0
    for row in rows:
        dish = (await db.execute(select(Dish).where(Dish.id == row.dish_id))).scalar_one()
        line_total = round(dish.price * row.quantity, 2)
        subtotal = round(subtotal + line_total, 2)
        items.append(
            {
                "dish_id": dish.id,
                "name": dish.name,
                "restaurant_id": row.restaurant_id,
                "quantity": row.quantity,
                "unit_price": dish.price,
                "line_total": line_total,
            }
        )

    return {
        "restaurant_id": rows[0].restaurant_id,
        "items": items,
        "subtotal": subtotal,
        "budget": user.budget,
        "within_budget": subtotal <= float(user.budget),
        "cart_hash": _cart_hash(user.id, items),
    }


async def preview_order(db: AsyncSession, user: User) -> dict:
    cart = await view_cart(db, user)
    if not cart["items"]:
        raise ValueError("Cart is empty")

    restaurant = (
        await db.execute(select(Restaurant).where(Restaurant.id == cart["restaurant_id"]))
    ).scalar_one()
    if not restaurant.is_open:
        raise ValueError(f"Restaurant '{restaurant.name}' is closed")

    dist_km, travel_mins = _travel_minutes(user.lat, user.lng, restaurant.lat, restaurant.lng)
    max_prep = 0
    for item in cart["items"]:
        dish = (await db.execute(select(Dish).where(Dish.id == item["dish_id"]))).scalar_one()
        allowed, reasons = validate_dish_for_user(
            user.diet, user.allergens, dish.veg_type, dish.jain_friendly, dish.allergens
        )
        if not allowed:
            raise ValueError(f"Cart violates guardrails for {dish.name}: {'; '.join(reasons)}")
        max_prep = max(max_prep, dish.prep_minutes)

    confirmation_id = "cnf_" + uuid.uuid4().hex[:16]
    expires_at = datetime.utcnow() + timedelta(minutes=15)
    conf = OrderConfirmation(
        id=confirmation_id,
        user_id=user.id,
        cart_hash=cart["cart_hash"],
        total_amount=cart["subtotal"],
        expires_at=expires_at,
        used_at=None,
    )
    db.add(conf)
    await db.commit()

    return {
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat() + "Z",
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "items": cart["items"],
        "total_amount": cart["subtotal"],
        "budget": user.budget,
        "exceeds_profile_budget": cart["subtotal"] > float(user.budget),
        "requires_high_value_confirmation": requires_high_value_confirmation(cart["subtotal"]),
        "estimated_eta_minutes": max_prep + travel_mins,
    }


async def place_order(db: AsyncSession, user: User, confirmation_id: str) -> dict:
    if not confirmation_id:
        raise ValueError("confirmation_id is required from preview_order")

    conf = (
        await db.execute(
            select(OrderConfirmation).where(
                OrderConfirmation.id == confirmation_id,
                OrderConfirmation.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if not conf:
        raise ValueError("Invalid confirmation_id")
    if conf.used_at is not None:
        raise ValueError("confirmation_id has already been used")
    if datetime.utcnow() > conf.expires_at:
        raise ValueError("confirmation_id has expired")

    cart = await view_cart(db, user)
    if not cart["items"]:
        raise ValueError("Cart is empty")
    if cart["cart_hash"] != conf.cart_hash:
        raise ValueError("Cart changed since preview_order; run preview_order again")

    restaurant = (
        await db.execute(select(Restaurant).where(Restaurant.id == cart["restaurant_id"]))
    ).scalar_one()
    if not restaurant.is_open:
        raise ValueError(f"Restaurant '{restaurant.name}' is closed")

    dist_km, travel_mins = _travel_minutes(user.lat, user.lng, restaurant.lat, restaurant.lng)
    max_prep = max(
        (await db.execute(select(Dish.prep_minutes).where(Dish.id == i["dish_id"]))).scalar_one()
        for i in cart["items"]
    )

    conf.used_at = datetime.utcnow()
    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        status="PLACED",
        total_amount=cart["subtotal"],
        eta_minutes=max_prep + travel_mins,
        items_json=cart["items"],
    )
    db.add(order)
    await db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    await db.commit()
    await db.refresh(order)

    return {
        "order_id": order.id,
        "status": order.status,
        "restaurant_id": order.restaurant_id,
        "total_amount": order.total_amount,
        "eta_minutes": order.eta_minutes,
        "items": order.items_json,
    }


def _simulated_status(order: Order) -> str:
    if order.status == "CANCELLED":
        return "CANCELLED"
    elapsed_secs = (datetime.utcnow() - order.created_at).total_seconds()
    stage_idx = min(len(ORDER_LIFECYCLE) - 1, int(elapsed_secs // 20))
    return ORDER_LIFECYCLE[stage_idx]


async def track_order(db: AsyncSession, user: User, order_id: str) -> dict:
    order = (
        await db.execute(
            select(Order).where(Order.id == order_id, Order.user_id == user.id)
        )
    ).scalar_one_or_none()
    if not order:
        raise ValueError(f"Order '{order_id}' not found")

    next_status = _simulated_status(order)
    if next_status != order.status:
        order.status = next_status
        await db.commit()

    return {
        "order_id": order.id,
        "status": order.status,
        "restaurant_id": order.restaurant_id,
        "total_amount": order.total_amount,
        "eta_minutes": order.eta_minutes,
        "items": order.items_json,
    }


async def cancel_order(db: AsyncSession, user: User, order_id: str) -> dict:
    order = (
        await db.execute(
            select(Order).where(Order.id == order_id, Order.user_id == user.id)
        )
    ).scalar_one_or_none()
    if not order:
        raise ValueError(f"Order '{order_id}' not found")

    current_status = _simulated_status(order)
    if current_status in ("OUT_FOR_DELIVERY", "DELIVERED"):
        raise ValueError(f"Cannot cancel order in status {current_status}")

    order.status = "CANCELLED"
    await db.commit()
    return {"order_id": order.id, "status": order.status}