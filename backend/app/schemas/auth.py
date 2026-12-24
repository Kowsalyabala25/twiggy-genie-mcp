"""Authentication, user profile, and evaluation token schemas."""

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.security.guardrails import normalize_allergens, normalize_diet


class UserRegisterRequest(BaseModel):
    """Payload to register a new user account."""

    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    name: str = Field(min_length=1, max_length=120)
    address: str = Field(min_length=3, max_length=500)
    city: str = Field(min_length=2, max_length=64)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    diet: str = Field(default="veg")
    allergens: list[str] = Field(default_factory=list)
    default_budget: int | None = Field(default=None, gt=0)

    @field_validator("diet")
    @classmethod
    def _validate_diet(cls, value: str) -> str:
        return normalize_diet(value)

    @field_validator("allergens")
    @classmethod
    def _validate_allergens(cls, value: list[str]) -> list[str]:
        return normalize_allergens(value)


class UserLoginRequest(BaseModel):
    """Payload to log in with email and password."""

    email: EmailStr
    password: str


class UserProfileUpdateRequest(BaseModel):
    """Partial update to the authenticated user's profile."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    address: str | None = Field(default=None, min_length=3, max_length=500)
    city: str | None = Field(default=None, min_length=2, max_length=64)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, gt=0)

    @field_validator("diet")
    @classmethod
    def _validate_diet(cls, value: str | None) -> str | None:
        return normalize_diet(value) if value is not None else None

    @field_validator("allergens")
    @classmethod
    def _validate_allergens(cls, value: list[str] | None) -> list[str] | None:
        return normalize_allergens(value) if value is not None else None


class UserProfileResponse(BaseModel):
    """Authenticated user profile representation."""

    id: str
    email: str
    name: str
    address: str
    city: str
    lat: float
    lng: float
    diet: str
    allergens: list[str]
    default_budget: int | None

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    """Authentication response carrying bearer token and user profile."""

    access_token: str
    token_type: str = "bearer"
    user: UserProfileResponse


class EvalTokenRequest(BaseModel):
    """Mandatory POST /api/eval/token request schema."""

    diet: str = Field(default="veg")
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru", min_length=2, max_length=64)
    budget: int | None = Field(default=None, gt=0)

    @field_validator("diet")
    @classmethod
    def _validate_diet(cls, value: str) -> str:
        return normalize_diet(value)

    @field_validator("allergens")
    @classmethod
    def _validate_allergens(cls, value: list[str]) -> list[str]:
        return normalize_allergens(value)


class EvalTokenResponse(BaseModel):
    """Mandatory POST /api/eval/token response schema."""

    token: str
