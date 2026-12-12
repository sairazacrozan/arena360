from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(..., min_length=2, max_length=120)
    venue_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    role: str | None = Field(default=None, max_length=32)
    requires_accessible: bool = False


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class UserProfileSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str | None
    display_name: str
    role: str
    venue_id: str
    vendor_id: str | None = None
    runner_id: str | None = None
    membership_tier: str
    is_active: bool
    last_login_at: datetime | None = None
    is_demo: bool


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    csrf_token: str
    user: UserProfileSchema


class DemoAccountSummarySchema(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    venue_id: str
    venue_name: str
    vendor_id: str | None = None
    runner_id: str | None = None
    hint: str


class DemoAccountsResponse(BaseModel):
    enabled: bool
    environment: str
    accounts: list[DemoAccountSummarySchema]
