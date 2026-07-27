from pydantic import BaseModel


class CheckinLocationCreate(BaseModel):
    name: str
    address: str | None = None
    latitude: float
    longitude: float


class CheckinLocationReview(BaseModel):
    approval_status: str


class RegisterLocationRequest(BaseModel):
    name: str
    address: str | None = None
    latitude: float
    longitude: float
