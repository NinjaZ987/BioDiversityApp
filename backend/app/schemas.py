from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    display_name: str = Field(min_length=1, max_length=120)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: Optional[str] = None
    is_public: bool = False


class MemberAdd(BaseModel):
    email: EmailStr
    role: Literal["owner", "editor", "viewer"] = "editor"


class ObservationCreate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    suggested_species: Optional[str] = Field(default=None, max_length=200)
    common_name: Optional[str] = Field(default=None, max_length=200)
    taxon_group: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = None
    detail: Optional[dict[str, Any]] = None
    observed_at: Optional[datetime] = None
