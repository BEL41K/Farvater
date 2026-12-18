"""HTTP API и раздача веб-интерфейса."""
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from app import db, java_bridge, leasing

Status = Literal["NEW", "APPROVED", "WAIT_LIMIT", "WAIT_STOCK", "REJECTED"]
FIELD_NAMES = {"client_id": "Клиент", "vehicle_id": "Техника", "advance_pct": "Аванс, %",
               "term_months": "Срок, мес.", "schedule_type": "График", "base_rate_bp": "Ставка",
               "fund_limit": "Лимит", "engine": "Движок", "inn": "ИНН", "name": "Название",
               "years_active": "Лет на рынке", "annual_revenue": "Годовая выручка", "status": "Статус", "contract_id": "Договор"}


class RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_id: int = Field(ge=1)
    vehicle_id: int = Field(ge=1)
    advance_pct: int = Field(ge=10, le=49)
    term_months: int = Field(ge=12, le=60)
    schedule_type: Literal["ANNUITY", "LINEAR"]


class QuoteBody(RequestBody):
    client_id: int | None = Field(None, ge=1)
    base_rate_bp: int = Field(db.DEFAULT_RATE_BP, ge=1, le=10_000)


class ClientBody(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    inn: str = Field(pattern=r"^([0-9]{10}|[0-9]{12})$")
    name: str = Field(min_length=1, max_length=200)
    years_active: int = Field(ge=0, le=200)
    annual_revenue: int = Field(ge=1, le=leasing.MAX_MONEY)


class AllocateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fund_limit: int = Field(ge=1, le=leasing.MAX_MONEY)
    base_rate_bp: int = Field(ge=1, le=10_000)
    engine: Literal["python", "java"] = "python"


@asynccontextmanager
async def lifespan(_app):
    conn = db.connect()
    db.init_schema(conn)
    conn.close()
    yield


app = FastAPI(title="Фарватер", lifespan=lifespan)


def connection():
    conn = db.connect()
    try:
        yield conn
    finally:
        conn.close()


def error(status, message):
    return JSONResponse({"detail": message}, status_code=status)


@app.exception_handler(RequestValidationError)
def invalid(_request: Request, exc: RequestValidationError):
    messages = []
    for item in exc.errors():
        field = item["loc"][-1]
        limits = item.get("ctx", {})
        if item["type"] == "greater_than_equal":
            text = f"должно быть не меньше {limits['ge']}"
        elif item["type"] == "less_than_equal":
            text = f"должно быть не больше {limits['le']}"
        elif item["type"] == "string_pattern_mismatch":
            text = "должно быть 10 или 12 цифр"
        elif item["type"] in ("missing", "string_too_short"):
            text = "не заполнено"
        else:
            text = "недопустимое значение"
        messages.append(f"Поле «{FIELD_NAMES.get(field, field)}»: {text}")
    return error(422, ". ".join(messages))


@app.exception_handler(db.NotFound)
def not_found(_request, exc):
    return error(404, str(exc))


@app.exception_handler(db.Conflict)
def conflict(_request, exc):
    return error(409, str(exc))


@app.exception_handler(ValueError)
def bad_value(_request, exc):
    return error(400, str(exc))


@app.exception_handler(java_bridge.JavaError)
def java_failed(_request, exc):
    return error(503, str(exc))


@app.get("/api/summary")
def summary(conn=Depends(connection)):
    return db.summary(conn)


@app.get("/api/clients")
def clients(conn=Depends(connection)):
    return db.list_clients(conn)


@app.post("/api/clients", status_code=201)
def create_client(body: ClientBody, conn=Depends(connection)):
    return db.create_client(conn, **body.model_dump())


@app.get("/api/client")
def client(inn: str, conn=Depends(connection)):
    return db.client_view(conn, inn.strip())


@app.get("/api/vehicles")
def vehicles(conn=Depends(connection)):
    return db.list_vehicles(conn)


@app.get("/api/requests")
def requests(status: Status | None = None, conn=Depends(connection)):
    return db.list_requests(conn, status)


@app.post("/api/requests", status_code=201)
def create_request(body: RequestBody, conn=Depends(connection)):
    return db.create_request(conn, **body.model_dump())


@app.get("/api/requests/{request_id}/score")
def score(request_id: int, conn=Depends(connection)):
    return db.score_breakdown(conn, request_id)


@app.post("/api/quote")
def quote(body: QuoteBody, conn=Depends(connection)):
    return db.quote(conn, **body.model_dump())


@app.post("/api/allocate")
def allocate(body: AllocateBody, conn=Depends(connection)):
    return db.run_allocation(conn, body.fund_limit, body.base_rate_bp, body.engine)


@app.get("/api/contracts")
def contracts(conn=Depends(connection)):
    return db.list_contracts(conn)


@app.get("/api/contracts/{contract_id}")
def contract(contract_id: int, conn=Depends(connection)):
    return db.get_contract(conn, contract_id)


@app.post("/api/contracts/{contract_id}/pay")
def pay(contract_id: int, conn=Depends(connection)):
    return db.pay_next(conn, contract_id)


@app.get("/office")
def office():
    return FileResponse(db.ROOT / "web" / "office.html")


app.mount("/", StaticFiles(directory=db.ROOT / "web", html=True), name="web")
