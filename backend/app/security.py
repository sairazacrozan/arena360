"""Restricted local demonstration identity dependency for Milestone 3.

Full JWT authentication is deferred to a later milestone. Write endpoints require
explicit demonstration identity headers (`X-Demo-Role` and `X-Demo-Actor-Id`)
and enforce strict role and resource-ownership checks on the backend.
"""
from dataclasses import dataclass
from fastapi import Header, HTTPException, status

ALLOWED_DEMO_ROLES = {"visitor", "vendor", "runner", "admin"}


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
