"""Admin-only read endpoint for the global command deck."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.routes.deps import require_admin
from app.schemas.common import Data
from app.schemas.overview import OverviewOut
from app.services import overview_service

router = APIRouter(
    prefix="/api/overview",
    tags=["overview"],
    dependencies=[Depends(require_admin)],
)


@router.get("", response_model=Data[OverviewOut])
def get_overview(db: Session = Depends(get_db)) -> dict:
    """Return one read-only snapshot for the overview page."""
    return {"data": overview_service.get_overview(db)}
