from typing import Annotated

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field


Code = Annotated[str, Field(min_length=1, max_length=32, pattern=r"^[A-Z0-9-]+$")]
PositiveInteger = Annotated[int, Field(strict=True, gt=0)]


class Scan(BaseModel):
    model_config = ConfigDict(frozen=True)

    scan_id: Code
    sku: Code
    quantity: PositiveInteger


class ScanResult(BaseModel):
    accepted: bool


router = APIRouter()


def create_app() -> FastAPI:
    app = FastAPI(title="Delivery receiving")
    app.state.deliveries = {
        "D-101": {"expected": {"A1": 5, "B2": 2}, "scans": {}},
        "D-102": {"expected": {"A1": 1}, "scans": {}},
    }
    app.include_router(router)
    return app


app = create_app()
