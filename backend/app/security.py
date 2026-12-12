"""Restricted local demonstration identity dependency for Milestone 3.

Full JWT authentication is deferred to a later milestone. Write endpoints require
explicit demonstration identity headers (`X-Demo-Role` and `X-Demo-Actor-Id`)
and enforce strict role and resource-ownership checks on the backend.
"""
from dataclasses import dataclass
from fastapi import Depends, Header, HTTPException, status
from app.config import get_settings

ALLOWED_DEMO_ROLES = {"visitor", "vendor", "runner", "admin"}
LOCAL_DEV_ENVIRONMENTS = {"development", "dev", "test", "local"}


@dataclass(frozen=True)
class DemoActor:
    role: str
    actor_id: str


def require_demo_actor(
    x_demo_role: str | None = Header(default=None, alias="X-Demo-Role"),
    x_demo_actor_id: str | None = Header(default=None, alias="X-Demo-Actor-Id"),
) -> DemoActor:
    if not x_demo_role or not x_demo_actor_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing demonstration identity headers (X-Demo-Role and X-Demo-Actor-Id).",
        )

    role = x_demo_role.strip().lower()
    actor_id = x_demo_actor_id.strip()
    if role not in ALLOWED_DEMO_ROLES or not actor_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid demonstration role or actor identity.",
        )

    return DemoActor(role=role, actor_id=actor_id)


def require_demo_admin_mutation(
    actor: DemoActor = Depends(require_demo_actor),
) -> DemoActor:
    settings = get_settings()
    if settings.environment.lower() not in LOCAL_DEV_ENVIRONMENTS or not settings.enable_demo_mutations:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demonstration gate mutations are restricted to local development environments.",
        )
    if actor.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role is required for GateFlow operational updates.",
        )
    return actor
