from pydantic import BaseModel, model_validator


class UpdateProfileSchema(BaseModel):
    email: str | None = None
    benachrichtigungsintervall: str | None = None


class ChangePasswordSchema(BaseModel):
    current_password: str
    new_password: str
    new_password_confirm: str

    @model_validator(mode='after')
    def passwords_match(self) -> 'ChangePasswordSchema':
        if self.new_password != self.new_password_confirm:
            raise ValueError('Passwords do not match')
        return self


class RegisterSchema(BaseModel):
    username: str
    email: str
    password: str
    password_confirm: str

    @model_validator(mode='after')
    def passwords_match(self) -> 'RegisterSchema':
        if self.password != self.password_confirm:
            raise ValueError('Passwords do not match')
        return self


class PasswortVergessenSchema(BaseModel):
    email: str


class PasswortResetSchema(BaseModel):
    new_password: str
    new_password_confirm: str

    @model_validator(mode='after')
    def passwords_match(self) -> 'PasswortResetSchema':
        if self.new_password != self.new_password_confirm:
            raise ValueError('Passwords do not match')
        return self


class EinladungRegisterSchema(BaseModel):
    username: str
    password: str
    password_confirm: str

    @model_validator(mode='after')
    def passwords_match(self) -> 'EinladungRegisterSchema':
        if self.password != self.password_confirm:
            raise ValueError('Passwords do not match')
        return self


class UserSchema(BaseModel):
    id: int
    username: str
    email: str
    is_staff: bool
    groups: list[str] = []
    permissions: list[str] = []
    benachrichtigungsintervall: str = 'TAEGLICH'

    model_config = {'from_attributes': True}
