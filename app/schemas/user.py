from pydantic import BaseModel, EmailStr, ConfigDict


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    email: EmailStr
    image_url: str | None = None
    provider: str
