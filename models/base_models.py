from pydantic import BaseModel, Field, Optional, field_validator
from entities.roles import Roles
from datetime import datetime


EMAIL_PATTERN = "^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"

class TestUser(BaseModel):
    """Тело запроса на создание пользователя POST /register и POST /user"""
    email: str = Field(..., pattern=EMAIL_PATTERN, description="Email пользователя")
    fullName: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=8, max_length=20)
    passwordRepeat: str = Field(..., min_length=8, max_length=20)
    roles: list[Roles] = [Roles.USER]
    verified: Optional[bool] = str
    banned: Optional[bool] = str

    @field_validator("passwordRepeat")
    def check_password_repeat(cls, value: str, info) -> str:
        """passwordRepeat обязан совпадать с password"""
        if "password" in info.data and value != info.data["password"]:
            raise ValueError("passwordRepeat не совпадает с password")
        return value


class RegisterUSerResponse(BaseModel):
    """Ответ на POST /register и POST /user"""
    id: str
    email: str
    fullName: str
    roles: list[Roles] = [Roles.USER]
    verified: bool
    createdAt: datetime
    banned: Optional[bool] = None












