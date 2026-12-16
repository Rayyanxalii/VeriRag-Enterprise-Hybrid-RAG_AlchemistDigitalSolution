"""Web application entry point. Start it with: uvicorn app.main:app --reload"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import activity, chat, documents, system
from app.config import get_settings
from app.container import build_container
from app.errors import FileTooLargeError, LLMRateLimitError, UserFacingError

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    container = build_container(settings)
    container.documents.fail_interrupted()
    app.state.container = container
    yield
    container.pool.close()


app = FastAPI(title="VeriRag API", lifespan=lifespan)


@app.exception_handler(UserFacingError)
async def handle_user_facing_error(request: Request, error: UserFacingError) -> JSONResponse:
    headers = {"Retry-After": str(error.retry_after_seconds)} if isinstance(error, LLMRateLimitError) else None
    return JSONResponse({"detail": str(error)}, status_code=error.status_code, headers=headers)


@app.middleware("http")
async def reject_oversized_requests(request: Request, call_next):
    """Refuse huge uploads before reading them. The exact file size is checked again later."""
    form_overhead = 1024 * 1024
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > settings.max_upload_bytes + form_overhead:
        error = FileTooLargeError(f"The file is larger than {settings.max_upload_mb} MB.")
        return JSONResponse({"detail": str(error)}, status_code=error.status_code)
    return await call_next(request)


# Added last, so it wraps everything above and error responses also carry CORS headers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-Admin-Password"],
)

for module in (system, documents, chat, activity):
    app.include_router(module.router)
