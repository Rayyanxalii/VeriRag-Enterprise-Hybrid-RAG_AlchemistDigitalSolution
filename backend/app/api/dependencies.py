import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request

from app.container import Container


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


def require_admin(container: ContainerDep, x_admin_password: Annotated[str, Header()] = "") -> None:
    """Protects upload and delete. Does nothing when ADMIN_PASSWORD is not configured."""
    expected = container.settings.admin_password
    # compare_digest takes the same time for every wrong password, so timing reveals nothing.
    if expected and not secrets.compare_digest(x_admin_password.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="The admin password is missing or wrong.")
