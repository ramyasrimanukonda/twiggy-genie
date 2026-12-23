import asyncio
import json
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from backend.db import Base, SessionLocal, engine
from backend.models import Dish, Restaurant

load_dotenv()


def normalize_allergens(raw) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(x).strip().lower() for x in raw if str(x).strip()]
    return [x.strip().lower() for x in str(raw).split(";") if x.strip()]


def chunked(items, size):
    for i in range(0, len(items), size):
        yield items[i : i + size]


async def main():
    base = Path("twiggy_genie_v1")
    restaurants = json.loads((base / "restaurants.json").read_text(encoding="utf-8"))
    dishes = json.loads((base / "dishes.json").read_text(encoding="utf-8"))

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    rest_rows = [
        {
            "id": str(r["id"]),
            "name": str(r.get("name", "")),
            "city": str(r.get("city", "")),
            "cuisine": str(r.get("cuisine", "")),
            "description": str(r.get("description", "")),
            "lat": float(r.get("lat", 0.0)),
            "lng": float(r.get("lng", 0.0)),
            "rating": float(r.get("rating", 4.0)),
            "open_hours": str(r.get("open_hours", "")),
            "is_open": bool(r.get("is_open", True)),
            "price_band": int(r.get("price_band", 2)),
        }
        for r in restaurants
    ]

    dish_rows = [
        {
            "id": str(d["id"]),
            "restaurant_id": str(d["restaurant_id"]),
            "name": str(d.get("name", "")),
            "veg_type": str(d.get("veg_type", "veg")).lower(),
            "jain_friendly": bool(d.get("jain_friendly", False)),
            "spice_level": int(d.get("spice_level", 3)),
            "allergens": normalize_allergens(d.get("allergens")),
            "price": float(d.get("price", 0.0)),
            "prep_minutes": int(d.get("prep_minutes", 20)),
            "rating": float(d.get("rating", 4.0)),
        }
        for d in dishes
    ]

    async with SessionLocal() as db:
        for batch in chunked(rest_rows, 200):
            stmt = pg_insert(Restaurant).values(batch)
            stmt = stmt.on_conflict_do_update(
                index_elements=[Restaurant.id],
                set_={
                    "name": stmt.excluded.name,
                    "city": stmt.excluded.city,
                    "cuisine": stmt.excluded.cuisine,
                    "description": stmt.excluded.description,
                    "lat": stmt.excluded.lat,
                    "lng": stmt.excluded.lng,
                    "rating": stmt.excluded.rating,
                    "open_hours": stmt.excluded.open_hours,
                    "is_open": stmt.excluded.is_open,
                    "price_band": stmt.excluded.price_band,
                },
            )
            await db.execute(stmt)

        for batch in chunked(dish_rows, 500):
            stmt = pg_insert(Dish).values(batch)
            stmt = stmt.on_conflict_do_update(
                index_elements=[Dish.id],
                set_={
                    "restaurant_id": stmt.excluded.restaurant_id,
                    "name": stmt.excluded.name,
                    "veg_type": stmt.excluded.veg_type,
                    "jain_friendly": stmt.excluded.jain_friendly,
                    "spice_level": stmt.excluded.spice_level,
                    "allergens": stmt.excluded.allergens,
                    "price": stmt.excluded.price,
                    "prep_minutes": stmt.excluded.prep_minutes,
                    "rating": stmt.excluded.rating,
                },
            )
            await db.execute(stmt)

        await db.commit()

        r_count = (await db.execute(select(func.count(Restaurant.id)))).scalar_one()
        d_count = (await db.execute(select(func.count(Dish.id)))).scalar_one()
        print(f"DB counts -> restaurants: {r_count}, dishes: {d_count}")


if __name__ == "__main__":
    asyncio.run(main())