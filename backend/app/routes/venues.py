from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.arena import (
    MenuItemAvailabilityUpdateRequest,
    MenuItemSchema,
    VendorMenuResponse,
    VenueDeliveryLocationsResponse,
    VenueDetailSchema,
    VenueGatesResponse,
    VenueRunnersResponse,
    VenueSecurityPolicySchema,
    VenueSummarySchema,
    VenueVendorsResponse,
)
from app.security import AuthenticatedUser, require_authenticated_actor
from app.services import venue_service

router = APIRouter(prefix="/api", tags=["venues"])


@router.get("/venues", response_model=list[VenueSummarySchema])
def get_venues(db: Session = Depends(get_db)) -> list[VenueSummarySchema]:
    return venue_service.list_venues(db)


@router.get("/venues/{venue_id}", response_model=VenueDetailSchema)
def get_venue(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    db: Session = Depends(get_db),
) -> VenueDetailSchema:
    return venue_service.get_venue_detail(db, venue_id)


@router.get("/venues/{venue_id}/gates", response_model=VenueGatesResponse)
def get_venue_gates(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    db: Session = Depends(get_db),
) -> VenueGatesResponse:
    return venue_service.list_venue_gates(db, venue_id)


@router.get("/venues/{venue_id}/vendors", response_model=VenueVendorsResponse)
def get_venue_vendors(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    db: Session = Depends(get_db),
) -> VenueVendorsResponse:
    return venue_service.list_venue_vendors(db, venue_id)


@router.get("/venues/{venue_id}/delivery-locations", response_model=VenueDeliveryLocationsResponse)
def get_venue_delivery_locations(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    db: Session = Depends(get_db),
) -> VenueDeliveryLocationsResponse:
    return venue_service.list_venue_delivery_locations(db, venue_id)


@router.get("/venues/{venue_id}/runners", response_model=VenueRunnersResponse)
def get_venue_runners(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    db: Session = Depends(get_db),
) -> VenueRunnersResponse:
    return venue_service.list_venue_runners(db, venue_id)


@router.get("/vendors/{vendor_id}/menu", response_model=VendorMenuResponse)
def get_vendor_menu(
    vendor_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    db: Session = Depends(get_db),
) -> VendorMenuResponse:
    return venue_service.get_vendor_menu(db, vendor_id)


@router.get("/venues/{venue_id}/security-policy", response_model=VenueSecurityPolicySchema)
def get_venue_security_policy(
    venue_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    db: Session = Depends(get_db),
) -> VenueSecurityPolicySchema:
    return venue_service.get_venue_security_policy(db, venue_id)


@router.get("/vendors/{vendor_id}/menu/manage", response_model=VendorMenuResponse)
def get_vendor_menu_manage(
    vendor_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> VendorMenuResponse:
    return venue_service.list_vendor_menu_manage(db, vendor_id, actor)


@router.patch("/vendors/{vendor_id}/menu/{item_id}", response_model=MenuItemSchema)
def update_vendor_menu_item(
    payload: MenuItemAvailabilityUpdateRequest,
    vendor_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$"),
    item_id: str = Path(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9-]+$"),
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> MenuItemSchema:
    return venue_service.update_vendor_menu_item(db, vendor_id, item_id, payload, actor)
