import sqlite3
from contextlib import asynccontextmanager
from uuid import UUID
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field
from printer_diagnostics import send_local_test
from print_queue import QueueConflict, print_queue

class Dish(BaseModel):
    dish_name: str = Field(..., description="Dish name")
    department: str = Field(..., description="Department handling the item, e.g. cozinha")


class OrderDish(BaseModel):
    dish: Dish
    amount: float = Field(..., ge=0.0, description="Quantity of the dish")
    dish_note: Optional[str] = Field(default=None, description="Optional note for the dish")


class Order(BaseModel):
    id: int
    date_time: str = Field(..., description="ISO 8601 timestamp, e.g. 2024-06-14T18:30:00.000Z")
    table_number: int
    order_dishes: List[OrderDish]
    order_note: Optional[str] = ""
    waiter: str
    is_outside: Optional[bool] = False


class BillDish(OrderDish):
    unit_price: float = Field(..., ge=0.0, description="Unit price of the dish")


class BillOrder(Order):
    company_name: str = Field("", description="Razao social")
    company_address: str = Field("", description="Endereco completo")
    company_cnpj: str = Field("", description="CNPJ")
    company_ie: str = Field("", description="Inscricao estadual")
    order_dishes: List[BillDish]
    subtotal: float = Field(..., ge=0.0, description="Subtotal do pedido")
    service_fee: float = Field(0.0, ge=0.0, description="Valor do servico")
    final_value: float = Field(..., ge=0.0, description="Total a pagar")
    access_key_url: str = Field("", description="URL de consulta Chave de acesso NFC-e")
    access_key: str = Field("", description="Chave de acesso NFC-e")
    qr_url: str = Field("", description="URL de consulta NFC-e")
    nfce_number: str = Field("", description="Número e Serie da NFC-e")
    nfce_series: str = Field("", description="Serie da NFC-e")
    emission_datetime: str = Field("", description="Data/hora emissao")
    authorization_protocol: str = Field("", description="Protocolo de autorizacao")
    authorization_datetime: str = Field("", description="Data/hora autorizacao")


class DashboardDailyEntry(BaseModel):
    date: Optional[str] = None
    total_additions: float
    total_tables: int


class DashboardSummaryPayload(BaseModel):
    start_date: str
    end_date: str
    total_additions: float
    total_tables: int
    printed_at: Optional[str] = None
    daily_breakdown: Optional[List[DashboardDailyEntry]] = None
    printed_by: Optional[str] = None


@asynccontextmanager
async def lifespan(app):
    print_queue.start()
    try:
        yield
    finally:
        print_queue.stop()


app = FastAPI(title="Printer API", version="1.0.0", lifespan=lifespan)


def enqueue(role, payload, key):
    try:
        result = print_queue.enqueue(role, payload.model_dump(), key)
    except QueueConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (sqlite3.Error, OSError) as exc:
        raise HTTPException(status_code=503, detail="Fila de impressão indisponível") from exc
    return result


@app.post("/print-bar", status_code=202)
def print_bar_endpoint(order: Order, idempotency_key: Optional[str] = Header(None)):
    return enqueue("bar", order, idempotency_key)


@app.post("/print-kitchen", status_code=202)
def print_kitchen_endpoint(order: Order, idempotency_key: Optional[str] = Header(None)):
    return enqueue("kitchen", order, idempotency_key)


@app.post("/print-bill", status_code=202)
def print_bill_endpoint(order: BillOrder, idempotency_key: Optional[str] = Header(None)):
    return enqueue("bill", order, idempotency_key)


@app.post("/print-dashboard-service-fee", status_code=202)
def print_dashboard_service_fee(payload: DashboardSummaryPayload,
                                idempotency_key: Optional[str] = Header(None)):
    return enqueue("report", payload, idempotency_key)


def require_local(request):
    if not request.client or request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(status_code=403, detail="Acesso local necessário")


class ReprintRequest(BaseModel):
    job_key: str
    request_id: UUID


@app.get("/local/queue")
def local_queue(request: Request):
    require_local(request)
    return print_queue.recent()


@app.post("/local/queue/reprint", status_code=202)
def local_reprint(payload: ReprintRequest, request: Request):
    require_local(request)
    try:
        return print_queue.reprint(payload.job_key, str(payload.request_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Trabalho não encontrado") from exc
    except QueueConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (ValueError, sqlite3.Error, OSError) as exc:
        raise HTTPException(status_code=503, detail="Fila indisponível") from exc


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.post("/local/test-print/{role}")
def test_print_endpoint(role: str, request: Request):
    try:
        send_local_test(role, request.client.host if request.client else "")
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Falha ao testar a impressora: {exc}") from exc
    return {"message": "Página de teste enviada ao spooler"}
