from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.integration import IntegrationTokenRequest
from app.services import integration_service

router = APIRouter(prefix="/api/integration", tags=["integration"])


@router.post("/oauth/token")
async def issue_token(payload: IntegrationTokenRequest, db: AsyncSession = Depends(get_db)):
    access_token, expires_in, scope = await integration_service.issue_token(
        db, payload.client_id, payload.client_secret
    )
    return success_response(
        {"access_token": access_token, "token_type": "bearer", "expires_in": expires_in, "scope": scope}
    )
