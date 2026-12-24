from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.agent_api import router as agent_router
from backend.auth_api import router as auth_router
from backend.commerce_api import router as commerce_router
from mcp_server.server import build_mcp_asgi_app, mcp

mcp_asgi = build_mcp_asgi_app()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(commerce_router)
app.include_router(agent_router)
app.mount("/mcp", mcp_asgi)


@app.get("/health")
async def health():
    return {"status": "ok"}