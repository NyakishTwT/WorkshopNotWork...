from contextlib import asynccontextmanager
from fastapi import FastAPI, Response, status
from pydantic import BaseModel
import psycopg
import structlog

from config import settings
from logging_config import setup_logging
from metrics import generate_latest, CONTENT_TYPE_LATEST
from middleware import ObservabilityMiddleware

setup_logging()
logger = structlog.get_logger()


def connect(timeout: int = None):
    if timeout:
        return psycopg.connect(settings.database_url, connect_timeout=timeout)
    return psycopg.connect(settings.database_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with connect() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS messages ("
            "id SERIAL PRIMARY KEY, author TEXT, text TEXT)"
        )
    yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(ObservabilityMiddleware)


class Message(BaseModel):
    author: str
    text: str


@app.get("/")
def index():
    return {"message": settings.greeting}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready(response: Response):
    try:
        with connect(timeout=2) as conn:
            conn.execute("SELECT 1")
        return {"status": "ready"}
    except Exception as e:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        logger.error("readiness_failed", error=str(e))
        return {"status": "not ready", "reason": str(e)}


@app.get("/messages")
def list_messages():
    with connect() as conn:
        rows = conn.execute(
            "SELECT author, text FROM messages ORDER BY id DESC"
        ).fetchall()
    return [{"author": author, "text": text} for author, text in rows]


@app.post("/messages")
def add_message(message: Message):
    with connect() as conn:
        conn.execute(
            "INSERT INTO messages (author, text) VALUES (%s, %s)",
            (message.author, message.text),
        )
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


class Alert(BaseModel):
    status: str
    labels: dict
    annotations: dict


class AlertPayload(BaseModel):
    version: str
    status: str
    alerts: list[Alert]


@app.post("/alerts/webhook")
async def alerts_webhook(payload: AlertPayload):
    logger.info("alert_received", payload=payload.model_dump())
    return {"status": "ok"}
