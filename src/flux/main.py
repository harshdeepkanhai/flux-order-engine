"""Composition root: the Order API.

Write path: ``POST /orders`` runs the place-order use-case (order + outbox in one
transaction). Read path: ``GET /orders/{id}`` serves the CQRS projection from Mongo
— it never touches the Postgres write side.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any, cast

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from flux.adapters.db.session import init_db, make_engine, make_sessionmaker
from flux.adapters.read_model.projector import orders_collection
from flux.application.place_order import place_order
from flux.config import get_settings
from flux.logging import configure_logging, log


class PlaceOrderRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=64)
    amount_cents: int = Field(gt=0)


class OrderAccepted(BaseModel):
    order_id: str
    status: str


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = make_engine(settings.pg_dsn)
    await init_db(engine)
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.orders = orders_collection(settings.mongo)
    log.info("api.started", service=settings.service_name)
    yield
    await engine.dispose()


app = FastAPI(title="flux-order-engine", version="0.1.0", lifespan=lifespan)


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    return cast(async_sessionmaker[AsyncSession], app.state.sessionmaker)


async def get_db(
    sm: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
) -> AsyncIterator[AsyncSession]:
    async with sm() as session:
        yield session


@app.post("/orders", response_model=OrderAccepted, status_code=status.HTTP_202_ACCEPTED)
async def create_order(
    req: PlaceOrderRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> OrderAccepted:
    order = await place_order(session, req.customer_id, req.amount_cents)
    log.info("order.placed", order_id=str(order.id), amount_cents=req.amount_cents)
    return OrderAccepted(order_id=str(order.id), status=order.status)


@app.get("/orders/{order_id}")
async def get_order(order_id: str) -> dict[str, Any]:
    doc: dict[str, Any] | None = await app.state.orders.find_one({"_id": order_id})
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "order not found in read model")
    return doc


@app.get("/healthz", tags=["ops"])
def healthz() -> dict[str, str]:
    return {"status": "ok"}
