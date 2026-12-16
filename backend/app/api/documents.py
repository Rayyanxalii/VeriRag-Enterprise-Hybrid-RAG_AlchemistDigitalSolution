import shutil
import tempfile
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, UploadFile

from app.api.dependencies import ContainerDep, require_admin
from app.api.schemas import DocumentOut
from app.ingestion.pipeline import IngestionPipeline

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("", response_model=list[DocumentOut])
def list_documents(container: ContainerDep):
    return container.documents.list_all()


@router.post("", response_model=DocumentOut, status_code=202, dependencies=[Depends(require_admin)])
def upload_document(
    file: UploadFile, department: Annotated[str, Form()], container: ContainerDep, background: BackgroundTasks
):
    """Returns immediately with status 'processing'. The client polls the list until it is ready."""
    with tempfile.NamedTemporaryFile(delete=False) as temporary:
        shutil.copyfileobj(file.file, temporary)
    path = Path(temporary.name)
    try:
        document = container.ingestion.register(path, file.filename or "", department)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    background.add_task(_process_and_clean_up, container.ingestion, path, document)
    return document


@router.delete("/{document_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_document(document_id: UUID, container: ContainerDep) -> None:
    if not container.documents.delete(str(document_id)):
        raise HTTPException(status_code=404, detail="This document does not exist.")


def _process_and_clean_up(ingestion: IngestionPipeline, path: Path, document: dict) -> None:
    try:
        ingestion.process(path, document)
    finally:
        path.unlink(missing_ok=True)
