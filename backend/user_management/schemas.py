from datetime import datetime

from pydantic import BaseModel, field_validator

from accounts.schemas import _validate_username


class PermissionSchema(BaseModel):
    id: int
    name: str
    codename: str
    app_label: str


class GroupDetailSchema(BaseModel):
    id: int
    name: str
    permissions: list[PermissionSchema] = []


class UserAdminSchema(BaseModel):
    id: int
    username: str
    email: str
    is_staff: bool
    is_active: bool
    groups: list[str] = []
    totp_active: bool = False


class UpdateUserAdminSchema(BaseModel):
    is_staff: bool | None = None
    is_active: bool | None = None
    groups: list[int] | None = None


class CreateUserSchema(BaseModel):
    username: str
    email: str = ''
    password: str
    is_staff: bool = False
    is_active: bool = True
    groups: list[int] = []

    @field_validator('username')
    @classmethod
    def username_valid(cls, v: str) -> str:
        return _validate_username(v)


class CreateGroupSchema(BaseModel):
    name: str
    permissions: list[int] = []


class UpdateGroupSchema(BaseModel):
    name: str | None = None
    permissions: list[int] | None = None


class BenutzerAenderungSchema(BaseModel):
    id: int
    zeitpunkt: datetime
    benutzer_id: int | None
    benutzer_name: str
    benutzer_geloescht: bool
    akteur_name: str
    aktion: str
    verein_id: int | None
    verein_name: str
    rolle: str
    details: dict


class BenutzerHistorieSchema(BaseModel):
    items: list[BenutzerAenderungSchema]
    total: int
