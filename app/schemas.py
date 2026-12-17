from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def is_valid_phone(value: str) -> bool:
    if not 10 <= len(value) <= 16:
        return False
    digits = value[1:] if value.startswith("+") else value
    return bool(digits) and digits.isascii() and digits.isdecimal() and digits[0] != "0"


class ClientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=10, max_length=16) # не буду привязываться к точной длине, так как могут быть иностранные клиенты

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Имя не должно состоять только из пробелов!")
        return value

    @field_validator("phone")
    @classmethod
    def phone_must_have_valid_format(cls, value: str) -> str:
        if not is_valid_phone(value):
            raise ValueError("Телефон должен быть в международном формате")
        return value


class PlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True) #создаем PlanRead напрямую из models.Plan

    id: int
    name: str
    visits_limit: int | None
    duration_days: int
    price: int


class MembershipCreate(BaseModel):
    plan_id: int = Field(gt=0)


class MembershipDetails(BaseModel):
    plan: PlanRead
    purchased_at: datetime
    expires_at: date
    remaining_visits: int | None


class ActiveMembershipDetails(BaseModel):
    plan_id: int
    plan_name: str
    visits_limit: int | None
    duration_days: int
    price: int
    purchased_at: datetime
    expires_at: date
    remaining_visits: int | None


class MembershipRead(MembershipDetails):
    id: int


class ClientRead(BaseModel):
    id: int
    name: str
    phone: str
    active_membership: ActiveMembershipDetails | None


class VisitRead(BaseModel):
    id: int
    membership_id: int
    visited_at: datetime
    remaining_visits: int | None


class VisitHistoryRead(BaseModel):
    id: int
    membership_id: int
    visited_at: datetime
