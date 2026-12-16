from datetime import date

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(InputModel):
    email: str = Field(min_length=3, max_length=254)
    name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        value = value.strip()
        if not value or any(ord(char) < 32 for char in value):
            raise ValueError("Enter a nonempty name without control characters.")
        return value


class LoginRequest(InputModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class BookingRequest(InputModel):
    room_id: str = Field(min_length=1, max_length=80)
    date: date
    slot: str = Field(pattern=r"^\d{2}:00$")
    party_size: StrictInt = Field(default=1, ge=1, le=100)
    purpose: str = Field(default="Study", min_length=1, max_length=200)

    @field_validator("purpose")
    @classmethod
    def valid_purpose(cls, value):
        value = value.strip()
        if not value or any(ord(char) < 32 for char in value):
            raise ValueError("Enter a nonempty purpose without control characters.")
        return value

