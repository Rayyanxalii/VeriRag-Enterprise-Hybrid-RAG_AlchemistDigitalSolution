from fastapi import APIRouter

from app.api.dependencies import ContainerDep
from app.api.schemas import ChatIn, ChatOut
from app.models import SearchFilters

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("", response_model=ChatOut)
def ask(body: ChatIn, container: ContainerDep):
    filters = SearchFilters(
        document_id=str(body.document_id) if body.document_id else None, department=body.department or None
    )
    result = container.answers.answer(body.question, filters)
    return ChatOut.from_result(result, container.settings)
