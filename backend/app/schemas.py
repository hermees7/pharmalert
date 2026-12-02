from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Comptes ---------------------------------------------------------------------------

class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)
    full_name: str = Field(default="", max_length=200)
    pharmacy_name: str = Field(min_length=2, max_length=200)
    notification_email: EmailStr | None = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(max_length=200)
    password: str = Field(min_length=10, max_length=200)


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    notification_email: str
    pharmacy_name: str


class ProfileUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    notification_email: EmailStr | None = None
    pharmacy_name: str | None = Field(default=None, min_length=2, max_length=200)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(min_length=10, max_length=200)


# --- Médicaments --------------------------------------------------------------------------

class MedicationOut(ORM):
    id: int
    cip13: str
    ean13: str
    cip7: str | None
    name: str
    presentation: str
    dci: str
    dosage: str
    form: str
    laboratory: str
    marketing_status: str
    is_marketed: bool
    ansm_status: str | None
    source: str


# --- Grossistes ---------------------------------------------------------------------------

class WholesalerOut(BaseModel):
    code: str
    name: str
    requires_credentials: bool
    is_demo: bool
    enabled: bool
    min_interval_minutes: int
    disabled_reason: str | None


class WholesalerAccountIn(BaseModel):
    wholesaler_code: str = Field(max_length=40)
    label: str = Field(default="", max_length=200)
    username: str | None = Field(default=None, max_length=300)
    password: str | None = Field(default=None, max_length=300)


class WholesalerAccountUpdateIn(BaseModel):
    label: str | None = Field(default=None, max_length=200)
    username: str | None = Field(default=None, max_length=300)
    password: str | None = Field(default=None, max_length=300)
    is_active: bool | None = None


class WholesalerAccountOut(ORM):
    """Les identifiants ne sont jamais renvoyés : seulement le fait qu'ils sont enregistrés."""

    id: int
    wholesaler_code: str
    label: str
    has_credentials: bool
    is_active: bool
    last_success_at: datetime | None
    last_error: str | None


# --- Surveillance ---------------------------------------------------------------------------

ALLOWED_INTERVALS = (0, 30, 60, 120, 240, 360)


class WatchCreateIn(BaseModel):
    medication_id: int
    wholesaler_codes: list[str] = Field(min_length=1, max_length=10)
    check_interval_minutes: int = 120
    notifications_enabled: bool = True


class WatchUpdateIn(BaseModel):
    notifications_enabled: bool | None = None
    check_interval_minutes: int | None = None
    wholesaler_account_id: int | None = None


class WatchOut(BaseModel):
    id: int
    medication: MedicationOut
    wholesaler_code: str
    wholesaler_name: str
    wholesaler_account_id: int | None
    notifications_enabled: bool
    check_interval_minutes: int
    effective_interval_minutes: int
    current_status: str | None
    current_status_since: datetime | None
    previous_status: str | None
    last_quantity: int | None
    last_checked_at: datetime | None
    last_back_in_stock_at: datetime | None
    order_url: str | None
    is_demo: bool
    last_error: str | None = None


class CheckOut(ORM):
    id: int
    checked_at: datetime
    wholesaler_code: str
    status: str
    quantity: int | None
    raw_label: str | None
    error: str | None
    status_changed: bool
    back_in_stock: bool
    is_demo: bool


class DashboardOut(BaseModel):
    total_watched_medications: int
    total_watches: int
    available: int
    unavailable: int
    uncertain: int
    recently_changed: int
    last_sync_at: datetime | None
    demo_watches: int
