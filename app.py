from collections import defaultdict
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


class SummaryItem(BaseModel):
    sku: str
    expected: int
    received: int
    delta: int


class Summary(BaseModel):
    complete: bool
    items: list[SummaryItem]


router = APIRouter()


@router.post(
    "/deliveries/{delivery_id}/scans",
    response_model=ScanResult,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"model": ScanResult}},
)
def register_scan(
    delivery_id: str, scan: Scan, request: Request, response: Response
) -> ScanResult:
    delivery = request.app.state.deliveries.get(delivery_id)
    if delivery is None:
        raise HTTPException(status_code=404, detail="Delivery not found")

    scans = delivery["scans"]
    existing = scans.get(scan.scan_id)
    if existing is not None:
        if existing != scan:
            raise HTTPException(status_code=409, detail="Scan ID already used")
        response.status_code = status.HTTP_200_OK
        return ScanResult(accepted=False)

    scans[scan.scan_id] = scan
    return ScanResult(accepted=True)


@router.get("/deliveries/{delivery_id}/summary", response_model=Summary)
def get_summary(delivery_id: str, request: Request) -> Summary:
    delivery = request.app.state.deliveries.get(delivery_id)
    if delivery is None:
        raise HTTPException(status_code=404, detail="Delivery not found")

    expected = delivery["expected"]
    received: dict[str, int] = defaultdict(int)
    for scan in delivery["scans"].values():
        received[scan.sku] += scan.quantity

    items = []
    for sku in sorted(expected.keys() | received.keys()):
        expected_quantity = expected.get(sku, 0)
        received_quantity = received.get(sku, 0)
        items.append(SummaryItem(
            sku=sku,
            expected=expected_quantity,
            received=received_quantity,
            delta=received_quantity - expected_quantity,
        ))
    return Summary(complete=all(item.delta == 0 for item in items), items=items)


def create_app() -> FastAPI:
    app = FastAPI(title="Delivery receiving")
    app.state.deliveries = {
        "D-101": {"expected": {"A1": 5, "B2": 2}, "scans": {}},
        "D-102": {"expected": {"A1": 1}, "scans": {}},
    }
    app.include_router(router)
    return app


app = create_app()
