from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.api.assets import router as assets_router
from app.api.dashboard import router as dashboard_router
from app.api.datasets import router as datasets_router
from app.api.governance import router as governance_router
from app.api.health import router as health_router
from app.api.incidents import router as incidents_router
from app.api.lineage import router as lineage_router
from app.api.observability import router as observability_router
from app.api.rca import router as rca_router
from app.api.reconciliation import router as reconciliation_router
from app.api.simulation import router as simulation_router
from app.api.trust import router as trust_router
from app.core.config import settings
from app.db.migrations import apply_safe_migrations
from app.db.seed_assets import seed_synthetic_assets
from app.db.seed_observability import seed_synthetic_observability
from app.db.session import Base, SessionLocal, engine
from app.models import asset as _asset_models  # noqa: F401
from app.models import governance as _governance_models  # noqa: F401
from app.models import observability as _observability_models  # noqa: F401
from app.models import operations as _operations_models  # noqa: F401
from app.services.governance_service import generate_governance_findings
from app.services.simulation_service import ensure_operations_initialized

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        Base.metadata.create_all(bind=engine)
        apply_safe_migrations(engine)
        with SessionLocal() as db:
            seed_synthetic_assets(db)
            seed_synthetic_observability(db)
            generate_governance_findings(db)
            ensure_operations_initialized(db)
    except SQLAlchemyError as exc:
        logger.warning("Skipping initial asset schema/seed setup (database unavailable): %s", exc)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Enterprise Data Trust & Operations Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix=settings.api_v1_prefix)
app.include_router(dashboard_router, prefix=settings.api_v1_prefix)
app.include_router(datasets_router, prefix=settings.api_v1_prefix)
app.include_router(simulation_router, prefix=settings.api_v1_prefix)
app.include_router(reconciliation_router, prefix=settings.api_v1_prefix)
app.include_router(incidents_router, prefix=settings.api_v1_prefix)
app.include_router(assets_router, prefix=settings.api_v1_prefix)
app.include_router(lineage_router, prefix=settings.api_v1_prefix)
app.include_router(observability_router, prefix=settings.api_v1_prefix)
app.include_router(rca_router, prefix=settings.api_v1_prefix)
app.include_router(trust_router, prefix=settings.api_v1_prefix)
app.include_router(governance_router, prefix=settings.api_v1_prefix)


@app.get("/")
def root():
    return {"message": "Welcome to DataPulse API", "docs": "/docs"}
