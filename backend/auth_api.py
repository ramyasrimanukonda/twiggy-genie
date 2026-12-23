import hashlib
import os
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.db import get_db
from backend.models import User

router = APIRouter()

DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


class EvalTokenRequest(BaseModel):
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: float = 500.0


class SignupRequest(BaseModel):
    email: str
    password: str = Field(min_length=6)
    city: str = "Bengaluru"
    address: str = "MG Road"
    lat: float = 12.9716
    lng: float = 77.5946
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    budget: float = 500.0


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    city: str | None = None
    address: str | None = None
    lat: float | None = None
    lng: float | None = None
    diet: DietType | None = None
    allergens: list[str] | None = None
    budget: float | None = None


def _hash_password(password: str, salt: str | None = None) -> str:
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 100_000)
    return f"{salt_hex}${dk.hex()}"


def _verify_password(password: str, stored: str | None) -> bool:
    if not stored or "$" not in stored:
        return False
    salt_hex, expected_hex = stored.split("$", 1)
    actual = _hash_password(password, salt_hex)
    actual_hex = actual.split("$", 1)[1]
    return secrets.compare_digest(actual_hex, expected_hex)


def _normalize_allergens(items: list[str]) -> list[str]:
    return sorted({a.strip().lower() for a in items if a and a.strip()})


def _extract_bearer(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty Bearer token")
    return token


async def get_current_user(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    token = _extract_bearer(authorization)
    user = (await db.execute(select(User).where(User.api_token == token))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user


@router.post("/api/eval/token")
async def create_eval_token(req: EvalTokenRequest, db: AsyncSession = Depends(get_db)):
    token = "tg_eval_" + secrets.token_urlsafe(24)
    user = User(
        email=f"eval_{secrets.token_hex(6)}@twiggy.local",
        city=req.city.strip() or "Bengaluru",
        diet=req.diet,
        allergens=_normalize_allergens(req.allergens),
        budget=float(req.budget),
        api_token=token,
    )
    db.add(user)
    await db.commit()
    return {"token": token, "user_id": user.id}


@router.post("/api/auth/signup")
async def signup(req: SignupRequest, db: AsyncSession = Depends(get_db)):
    email = req.email.strip().lower()
    existing = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    token = "tg_" + secrets.token_urlsafe(24)
    user = User(
        email=email,
        password_hash=_hash_password(req.password),
        city=req.city.strip() or "Bengaluru",
        address=req.address.strip() or "MG Road",
        lat=req.lat,
        lng=req.lng,
        diet=req.diet,
        allergens=_normalize_allergens(req.allergens),
        budget=float(req.budget),
        api_token=token,
    )
    db.add(user)
    await db.commit()
    return {
        "token": token,
        "user_id": user.id,
        "email": user.email,
        "city": user.city,
        "address": user.address,
        "diet": user.diet,
        "allergens": user.allergens,
        "budget": user.budget,
    }


@router.post("/api/auth/login")
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)):
    email = req.email.strip().lower()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user or not _verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return {
        "token": user.api_token,
        "user_id": user.id,
        "email": user.email,
        "city": user.city,
        "address": user.address,
        "diet": user.diet,
        "allergens": user.allergens,
        "budget": user.budget,
    }


@router.get("/api/me")
async def get_me(user: User = Depends(get_current_user)):
    return {
        "user_id": user.id,
        "email": user.email,
        "city": user.city,
        "address": user.address,
        "lat": user.lat,
        "lng": user.lng,
        "diet": user.diet,
        "allergens": user.allergens,
        "budget": user.budget,
    }


@router.patch("/api/me")
async def update_me(
    req: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if req.city is not None:
        user.city = req.city.strip()
    if req.address is not None:
        user.address = req.address.strip()
    if req.lat is not None:
        user.lat = req.lat
    if req.lng is not None:
        user.lng = req.lng
    if req.diet is not None:
        user.diet = req.diet
    if req.allergens is not None:
        user.allergens = _normalize_allergens(req.allergens)
    if req.budget is not None:
        user.budget = float(req.budget)
    await db.commit()
    return await get_me(user)