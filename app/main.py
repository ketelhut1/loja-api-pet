from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
import json
import os
from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "best_sellers_cats.json"
load_dotenv(BASE_DIR.parent / ".env")


class Product(BaseModel):
    id: str
    title: str
    category: str = "cats"
    price_brl: float = Field(ge=0)
    currency: Literal["BRL"] = "BRL"
    monthly_sales: int = Field(ge=0)
    rating: float = Field(ge=0, le=5)
    supplier: str = "AliExpress"
    image_url: str
    product_url: str
    tags: list[str] = []


class SyncResponse(BaseModel):
    message: str
    total_products: int
    source: str
    synced_at: str


class ProductIn(BaseModel):
    id: str | None = None
    product_id: str | None = None
    item_id: str | None = None
    title: str | None = None
    product_title: str | None = None
    name: str | None = None
    category: str | None = "cats"
    segment: str | None = None
    price_brl: float | None = None
    price: float | None = None
    sale_price: float | None = None
    monthly_sales: int | None = None
    sales: int | None = None
    sold: int | None = None
    orders: int | None = None
    rating: float | None = None
    score: float | None = None
    supplier: str | None = "AliExpress"
    image_url: str | None = None
    image: str | None = None
    product_url: str | None = None
    url: str | None = None
    tags: list[str] | None = None


class SyncPayload(BaseModel):
    products: list[ProductIn]


class Settings(BaseModel):
    api_key: str
    data_ttl_seconds: int
    profit_multiplier: float
    aliexpress_feed_url: str | None
    aliexpress_source_name: str
    aliexpress_auth_mode: Literal["none", "bearer", "x-api-key"]
    aliexpress_auth_token: str | None


@lru_cache
def get_settings() -> Settings:
    return Settings(
        api_key=os.getenv("API_KEY", "troque-essa-chave"),
        data_ttl_seconds=int(os.getenv("DATA_TTL_SECONDS", "180")),
        profit_multiplier=float(os.getenv("PROFIT_MULTIPLIER", "1.6")),
        aliexpress_feed_url=os.getenv("ALIEXPRESS_FEED_URL"),
        aliexpress_source_name=os.getenv("ALIEXPRESS_SOURCE_NAME", "aliexpress-feed"),
        aliexpress_auth_mode=os.getenv("ALIEXPRESS_AUTH_MODE", "none"),
        aliexpress_auth_token=os.getenv("ALIEXPRESS_AUTH_TOKEN"),
    )


def load_products() -> list[Product]:
    if not DATA_FILE.exists():
        return []
    with DATA_FILE.open("r", encoding="utf-8") as file:
        raw = json.load(file)
    return [Product(**item) for item in raw]


def save_products(products: list[Product]) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with DATA_FILE.open("w", encoding="utf-8") as file:
        json.dump([p.model_dump() for p in products], file, ensure_ascii=False, indent=2)


CACHE = {
    "expires_at": datetime.now(timezone.utc),
    "products": [],
}


def get_products_cached() -> list[Product]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    if now >= CACHE["expires_at"]:
        CACHE["products"] = load_products()
        CACHE["expires_at"] = now + timedelta(seconds=settings.data_ttl_seconds)
    return CACHE["products"]


def invalidate_cache() -> None:
    CACHE["expires_at"] = datetime.now(timezone.utc)


def verify_api_key(x_api_key: str = Header(default="")) -> None:
    settings = get_settings()
    if x_api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="API key inválida")


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize_external_product(item: dict[str, Any], idx: int) -> Product:
    product_id = (
        str(item.get("id") or item.get("product_id") or item.get("item_id") or f"ali-ext-{idx}")
    )
    title = str(item.get("title") or item.get("product_title") or item.get("name") or "Produto sem título")
    category = str(item.get("category") or item.get("segment") or "cats")
    price_brl = _to_float(item.get("price_brl") or item.get("price") or item.get("sale_price"), 0.0)
    monthly_sales = _to_int(
        item.get("monthly_sales") or item.get("sales") or item.get("sold") or item.get("orders"),
        0,
    )
    rating = _to_float(item.get("rating") or item.get("score"), 4.5)
    supplier = str(item.get("supplier") or "AliExpress")
    image_url = str(item.get("image_url") or item.get("image") or "")
    product_url = str(item.get("product_url") or item.get("url") or "")
    tags_raw = item.get("tags") or []
    tags = [str(tag) for tag in tags_raw] if isinstance(tags_raw, list) else []

    return Product(
        id=product_id,
        title=title,
        category=category,
        price_brl=price_brl,
        monthly_sales=monthly_sales,
        rating=min(max(rating, 0), 5),
        supplier=supplier,
        image_url=image_url,
        product_url=product_url,
        tags=tags,
    )


def normalize_external_product_model(item: ProductIn, idx: int) -> Product:
    return normalize_external_product(item.model_dump(exclude_none=True), idx)


def fetch_external_products(settings: Settings) -> list[Product]:
    if not settings.aliexpress_feed_url:
        raise HTTPException(
            status_code=400,
            detail="Defina ALIEXPRESS_FEED_URL no .env para sincronização real.",
        )

    headers: dict[str, str] = {}
    if settings.aliexpress_auth_mode == "bearer":
        if not settings.aliexpress_auth_token:
            raise HTTPException(status_code=400, detail="Falta ALIEXPRESS_AUTH_TOKEN para auth bearer.")
        headers["Authorization"] = f"Bearer {settings.aliexpress_auth_token}"
    elif settings.aliexpress_auth_mode == "x-api-key":
        if not settings.aliexpress_auth_token:
            raise HTTPException(status_code=400, detail="Falta ALIEXPRESS_AUTH_TOKEN para x-api-key.")
        headers["x-api-key"] = settings.aliexpress_auth_token

    try:
        with httpx.Client(timeout=20) as client:
            response = client.get(settings.aliexpress_feed_url, headers=headers)
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Erro ao sincronizar feed: {exc}") from exc

    data = payload.get("products", payload) if isinstance(payload, dict) else payload
    if not isinstance(data, list):
        raise HTTPException(status_code=422, detail="Feed inválido: esperado array ou { products: [] }.")

    products = [normalize_external_product(item, idx) for idx, item in enumerate(data, start=1)]
    cats_only = [p for p in products if "cat" in p.category.lower() or "gato" in p.category.lower() or p.category.lower() == "cats"]
    return cats_only or products


app = FastAPI(
    title="PetsFriendly API",
    description="API de produtos mais vendidos para gatos (base AliExpress/DSers-ready).",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/store/home")
def get_store_home(limit: int = Query(default=8, ge=1, le=50)) -> dict:
    products = get_products_cached()
    cats = [p for p in products if p.category.lower() == "cats"]
    ranked = sorted(cats, key=lambda p: p.monthly_sales, reverse=True)
    return {
        "store": "Pet Friendly",
        "segment": "gatos",
        "hero_title": "Mais vendidos para gatos",
        "products": ranked[:limit],
    }


@app.get("/api/v1/frontend/cards")
def get_frontend_cards(limit: int = Query(default=12, ge=1, le=60)) -> list[dict[str, Any]]:
    products = get_best_sellers(limit)
    settings = get_settings()
    return [
        {
            "id": p.id,
            "title": p.title,
            "cost_price_brl": p.price_brl,
            "sale_price_brl": round(p.price_brl * settings.profit_multiplier, 2),
            "monthly_sales": p.monthly_sales,
            "rating": p.rating,
            "image_url": p.image_url,
            "badge": "Mais vendido",
        }
        for p in products
    ]


@app.post("/api/v1/sync/push", response_model=SyncResponse)
def sync_push_data(payload: SyncPayload, _: None = Depends(verify_api_key)) -> SyncResponse:
    products = [normalize_external_product_model(item, idx) for idx, item in enumerate(payload.products, start=1)]
    cats_only = [
        p for p in products if "cat" in p.category.lower() or "gato" in p.category.lower() or p.category.lower() == "cats"
    ]
    final_products = cats_only or products
    save_products(final_products)
    invalidate_cache()
    return SyncResponse(
        message="Sincronização push concluída com sucesso.",
        total_products=len(final_products),
        source="push-webhook",
        synced_at=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/api/v1/products", response_model=list[Product])
def get_products(
    category: str = Query(default="cats"),
    min_sales: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[Product]:
    products = get_products_cached()
    filtered = [
        p for p in products if p.category.lower() == category.lower() and p.monthly_sales >= min_sales
    ]
    ranked = sorted(filtered, key=lambda p: p.monthly_sales, reverse=True)
    return ranked[offset : offset + limit]


@app.get("/api/v1/products/ali/cats/best-sellers", response_model=list[Product])
def get_best_sellers(limit: int = Query(default=20, ge=1, le=200)) -> list[Product]:
    products = get_products_cached()
    cats = [p for p in products if p.category.lower() == "cats"]
    ranked = sorted(cats, key=lambda p: p.monthly_sales, reverse=True)
    return ranked[:limit]


@app.get("/api/v1/products/{product_id}", response_model=Product)
def get_product_by_id(product_id: str) -> Product:
    products = get_products_cached()
    for product in products:
        if product.id == product_id:
            return product
    raise HTTPException(status_code=404, detail="Produto não encontrado")


@app.post("/api/v1/sync/mock-ali", response_model=SyncResponse)
def sync_mock_ali_data(_: None = Depends(verify_api_key)) -> SyncResponse:
    """
    Simula sincronização de mais vendidos do AliExpress.
    Em produção, aqui você conecta a API real do DSers/AliExpress.
    """
    products = load_products()
    save_products(products)
    invalidate_cache()
    return SyncResponse(
        message="Sincronização mock concluída com sucesso.",
        total_products=len(products),
        source="mock-local",
        synced_at=datetime.now(timezone.utc).isoformat(),
    )


@app.post("/api/v1/sync/aliexpress", response_model=SyncResponse)
def sync_aliexpress_data(_: None = Depends(verify_api_key)) -> SyncResponse:
    settings = get_settings()
    products = fetch_external_products(settings)

    save_products(products)
    invalidate_cache()
    return SyncResponse(
        message="Sincronização AliExpress concluída com sucesso.",
        total_products=len(products),
        source=settings.aliexpress_source_name,
        synced_at=datetime.now(timezone.utc).isoformat(),
    )
