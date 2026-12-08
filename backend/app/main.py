from contextlib import asynccontextmanager
import logging
import os
import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from .config import settings
from .metrics import observe_request, render_metrics
from .db import init_db
from .routers import analytics, auth, documents, events, exports, reports, settings as settings_router, templates, verification
from .services.security import decode_access_token
from .services.embedder import EmbeddingError
from .services.seed import assign_unowned_events, seed_demo_data
from .services.template_service import seed_builtin_templates


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.require_secure_jwt()
    init_db()
    seed_builtin_templates()
    if settings.demo_seed_enabled:
        seed_demo_data(force=False)
    assign_unowned_events()
    yield


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("eventscribe")

sentry_dsn = os.getenv("SENTRY_DSN", "").strip()
if sentry_dsn:
    try:
        import sentry_sdk

        sentry_sdk.init(dsn=sentry_dsn, send_default_pii=False, traces_sample_rate=0.1)
        logger.info("Sentry error reporting is enabled")
    except ImportError:
        logger.warning("SENTRY_DSN is set but sentry-sdk is not installed")

app = FastAPI(
    title="EventScribe AI API",
    description="Intelligent Automated Institutional Report Generation System using AI and RAG",
    version="1.0.0",
    lifespan=lifespan,
)

class QueryTokenMiddleware(BaseHTTPMiddleware):
    """Lets file downloads and images send the JWT when a header cannot be set."""

    async def dispatch(self, request: Request, call_next):
        token = request.query_params.get("access_token")
        if token and "authorization" not in {k.decode("latin1").lower() for k, _ in request.scope["headers"]}:
            headers = list(request.scope["headers"])
            headers.append((b"authorization", f"Bearer {token}".encode()))
            request.scope["headers"] = headers
        if request.url.path.startswith("/api/data"):
            raw = token
            if not raw:
                auth = request.headers.get("authorization", "")
                raw = auth[7:] if auth.lower().startswith("bearer ") else ""
            if not raw:
                return JSONResponse({"detail": "Authentication required"}, status_code=401)
            try:
                decode_access_token(raw)
            except Exception:
                return JSONResponse({"detail": "Invalid or expired authentication token"}, status_code=401)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("request failed %s %s", request.method, request.url.path)
            raise
        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)
        observe_request(request.method, route_path, response.status_code, time.perf_counter() - started)
        return response


app.add_middleware(QueryTokenMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve charts & uploaded image thumbnails under /api/data
app.mount("/api/data", StaticFiles(directory=str(settings.data_path)), name="data")

app.include_router(auth.router)
app.include_router(events.router)
app.include_router(documents.router)
app.include_router(verification.router)
app.include_router(analytics.router)
app.include_router(templates.router)
app.include_router(reports.router)
app.include_router(exports.router)
app.include_router(settings_router.router)


@app.exception_handler(EmbeddingError)
async def embedding_unavailable(_request: Request, exc: EmbeddingError):
    return JSONResponse({"detail": str(exc)}, status_code=503)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "eventscribe-ai-backend"}


@app.get("/metrics")
def metrics():
    return Response(content=render_metrics(), media_type="text/plain; version=0.0.4; charset=utf-8")
