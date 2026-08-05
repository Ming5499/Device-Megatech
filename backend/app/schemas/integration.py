from pydantic import BaseModel


class IntegrationTokenRequest(BaseModel):
    client_id: str
    client_secret: str
    grant_type: str
