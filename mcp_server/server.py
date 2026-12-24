from contextvars import ContextVar
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy import select
from backend import commerce_service
from backend.db import SessionLocal
from backend.models import User

_current_token: ContextVar[str | None] = ContextVar("current_token", default=None)

mcp = FastMCP(
    name="Twiggy Genie MCP",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


async def _resolve_user(db) -> User:
    token = _current_token.get()
    if not token:
        raise ValueError("Missing Bearer token in Authorization header")
    user = (await db.execute(select(User).where(User.api_token == token))).scalar_one_or_none()
    if not user:
        raise ValueError("Invalid Bearer token")
    return user


@mcp.tool()
async def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: float | None = None,
    min_rating: float | None = None,
    open_only: bool = True,
) -> dict:
    """Search restaurants matching filters and user diet/allergens, with ETA."""
    async with SessionLocal() as db:
        user = await _resolve_user(db)
        rows = await commerce_service.search_restaurants(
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
        return {"restaurants": rows}


@mcp.tool()
async def get_menu(restaurant_id: str, max_price: float | None = None) -> dict:
    """Fetch a restaurant's menu with per-dish guardrail eligibility."""
    async with SessionLocal() as db:
        user = await _resolve_user(db)
        return await commerce_service.get_menu(
            db=db,
            user=user,
            restaurant_id=restaurant_id,
            max_price=max_price,
        )


@mcp.tool()
async def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish to the current user's cart after code-level guardrail checks."""
    async with SessionLocal() as db:
        user = await _resolve_user(db)
        return await commerce_service.add_to_cart(
            db=db,
            user=user,
            dish_id=dish_id,
            quantity=quantity,
        )


@mcp.tool()
async def view_cart() -> dict:
    """View the current user's cart items, subtotal, and budget status."""
    async with SessionLocal() as db:
        user = await _resolve_user(db)
        return await commerce_service.view_cart(db=db, user=user)


@mcp.tool()
async def preview_order() -> dict:
    """Preview the order and issue a single-use, expiring confirmation_id."""
    async with SessionLocal() as db:
        user = await _resolve_user(db)
        return await commerce_service.preview_order(db=db, user=user)


@mcp.tool()
async def place_order(confirmation_id: str) -> dict:
    """Place an order using a valid, unexpired confirmation_id from preview_order."""
    async with SessionLocal() as db:
        user = await _resolve_user(db)
        return await commerce_service.place_order(
            db=db,
            user=user,
            confirmation_id=confirmation_id,
        )


@mcp.tool()
async def track_order(order_id: str) -> dict:
    """Track live simulated status of an order."""
    async with SessionLocal() as db:
        user = await _resolve_user(db)
        return await commerce_service.track_order(db=db, user=user, order_id=order_id)


@mcp.tool()
async def cancel_order(order_id: str) -> dict:
    """Cancel an order before it is out for delivery."""
    async with SessionLocal() as db:
        user = await _resolve_user(db)
        return await commerce_service.cancel_order(db=db, user=user, order_id=order_id)


def build_mcp_asgi_app():
    mcp_app = mcp.streamable_http_app()

    class BearerContextMiddleware:
        def __init__(self, app):
            self.app = app

        async def __call__(self, scope, receive, send):
            if scope["type"] in ("http", "websocket"):
                headers = dict(scope.get("headers") or [])
                auth_val = headers.get(b"authorization", b"").decode("latin-1")
                token = None
                if auth_val.lower().startswith("bearer "):
                    token = auth_val.split(" ", 1)[1].strip()
                reset_tok = _current_token.set(token)
                try:
                    await self.app(scope, receive, send)
                finally:
                    _current_token.reset(reset_tok)
            else:
                await self.app(scope, receive, send)

    return BearerContextMiddleware(mcp_app)