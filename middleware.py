import time
import uuid
import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from metrics import REQUEST_COUNT, REQUEST_LATENCY

logger = structlog.get_logger()

class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        start = time.perf_counter()
        
        response = await call_next(request)
        
        duration = time.perf_counter() - start
        path = request.url.path

        if path not in ("/metrics", "/health", "/ready"):
            REQUEST_COUNT.labels(
                method=request.method, path=path, status_code=response.status_code
            ).inc()
            REQUEST_LATENCY.labels(
                method=request.method, path=path
            ).observe(duration)

        logger.info(
            "request",
            method=request.method,
            path=path,
            status_code=response.status_code,
            duration_ms=round(duration * 1000, 2),
            request_id=request_id,
        )
        return response