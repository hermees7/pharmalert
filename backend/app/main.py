"""Point d'entrée de l'API PharmAlerte (FastAPI)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import init_db
from app.routers import auth, medications, watches, wholesalers
from app.security import configure_logging

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    init_db()
    yield


app = FastAPI(
    title="PharmAlerte API",
    description="Surveillance des disponibilités de médicaments chez les grossistes-répartiteurs.",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if get_settings().is_production else "/api/docs",
    openapi_url=None if get_settings().is_production else "/api/openapi.json",
)


@app.middleware("http")
async def csrf_and_security_headers(request: Request, call_next):
    # Protection CSRF : les requêtes qui modifient des données doivent porter cet en-tête,
    # qu'un formulaire d'un autre site ne peut pas ajouter (en plus du cookie SameSite=Lax).
    if request.method not in SAFE_METHODS and request.url.path.startswith("/api/"):
        if request.headers.get("x-requested-with") != "pharmalerte":
            return JSONResponse({"detail": "Requête refusée."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.include_router(auth.router)
app.include_router(medications.router)
app.include_router(wholesalers.router)
app.include_router(watches.router)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}
