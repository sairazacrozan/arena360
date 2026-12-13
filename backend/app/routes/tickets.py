from fastapi import APIRouter, Depends, Path, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.tickets import (
    DemoPassRequest,
    GateThroughputResponse,
    TicketDetailSchema,
    TicketQrResponse,
    TicketValidateRequest,
    TicketValidateResponse,
    TicketValidationLogSchema,
)
from app.security import AuthenticatedUser, require_authenticated_actor
from app.services import ticket_service

router = APIRouter(prefix="/api", tags=["tickets"])


@router.post("/tickets/demo-pass", response_model=TicketDetailSchema)
def issue_demo_venue_pass(
    payload: DemoPassRequest,
    request: Request,
    response: Response,
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> TicketDetailSchema:
    forwarded_for = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    client_ip = forwarded_for or (request.client.host if request.client else "unknown")
    ticket, created = ticket_service.issue_demo_pass_for_visitor(
        db, payload, actor, client_ip=client_ip
    )
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return ticket


@router.get("/tickets", response_model=list[TicketDetailSchema])
def get_tickets(
    venue_id: str | None = Query(default=None, min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> list[TicketDetailSchema]:
    return ticket_service.list_tickets_for_actor(db, actor, venue_id=venue_id)


@router.get("/tickets/{ticket_id}", response_model=TicketDetailSchema)
def get_ticket_by_id(
    ticket_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> TicketDetailSchema:
    return ticket_service.get_ticket_detail(db, ticket_id, actor)


@router.get("/tickets/{ticket_id}/qr", response_model=TicketQrResponse)
def get_ticket_qr_code(
    ticket_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> TicketQrResponse:
    return ticket_service.get_ticket_qr(db, ticket_id, actor)


@router.post("/tickets/validate", response_model=TicketValidateResponse)
def validate_ticket(
    payload: TicketValidateRequest,
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> TicketValidateResponse:
    return ticket_service.validate_ticket_entry(db, payload, actor)


@router.get("/admin/venues/{venue_id}/ticket-validations", response_model=list[TicketValidationLogSchema])
def get_venue_ticket_validations(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> list[TicketValidationLogSchema]:
    return ticket_service.list_ticket_validations(db, venue_id, actor)


@router.get("/admin/venues/{venue_id}/ticket-throughput", response_model=GateThroughputResponse)
def get_venue_ticket_throughput(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> GateThroughputResponse:
    return ticket_service.get_venue_ticket_throughput(db, venue_id, actor)
