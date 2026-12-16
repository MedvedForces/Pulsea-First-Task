from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ClientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=10, max_length=16)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Имя не должно быть пустым")
        return value

    @field_validator("phone")
    @classmethod
    def phone_must_have_valid_format(cls, value: str) -> str:
        digits = value[1:] if value.startswith("+") else value
        if not digits.isascii() or not digits.isdecimal() or not digits or digits[0] == "0":
            raise ValueError("Телефон должен быть в международном формате")
        return value


class PlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    visits_limit: int | None
    duration_days: int
    price: int


class MembershipCreate(BaseModel):
    plan_id: int = Field(gt=0)


class MembershipRead(BaseModel):
    id: int
    plan: PlanRead
    purchased_at: datetime
    expires_at: date
    remaining_visits: int | None


class ClientRead(BaseModel):
    id: int
    name: str
    phone: str
    active_membership: MembershipRead | None


class VisitRead(BaseModel):
    id: int
    membership_id: int
    visited_at: datetime
    remaining_visits: int | None


class VisitHistoryRead(BaseModel):
    id: int
    membership_id: int
    visited_at: datetime
