from fastapi import APIRouter

from app.api.dependencies import ContainerDep
from app.api.schemas import ConfigOut
from app.config import DEPARTMENTS
from app.ingestion.parsers import PARSERS

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health() -> dict:
    """Render calls this. It skips the database, so a short database outage does not restart the server."""
    return {"status": "ok"}


@router.get("/config", response_model=ConfigOut)
def config(container: ContainerDep):
    return {
        "departments": DEPARTMENTS,
        "file_types": list(PARSERS),
        "max_upload_mb": container.settings.max_upload_mb,
        "admin_password_required": bool(container.settings.admin_password),
    }
