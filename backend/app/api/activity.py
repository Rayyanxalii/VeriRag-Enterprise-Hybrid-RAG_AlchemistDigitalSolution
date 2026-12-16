from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import ContainerDep
from app.api.schemas import ActivityOut

router = APIRouter(prefix="/api/activity", tags=["activity"])


@router.get("", response_model=ActivityOut)
def get_activity(container: ContainerDep, limit: Annotated[int, Query(ge=1, le=200)] = 50):
    return {"summary": container.query_logs.summary(), "logs": container.query_logs.recent(limit)}
