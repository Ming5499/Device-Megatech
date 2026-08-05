from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_integration_client
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.integration import IntegrationTokenRequest
from app.services import integration_service

router = APIRouter(prefix="/api/integration", tags=["integration"])


@router.post("/oauth/token")
async def issue_token(payload: IntegrationTokenRequest, db: AsyncSession = Depends(get_db)):
    access_token, expires_in, scope = await integration_service.issue_token(
        db, payload.client_id, payload.client_secret, payload.grant_type
    )
    return success_response(
        {"access_token": access_token, "token_type": "bearer", "expires_in": expires_in, "scope": scope}
    )


@router.get("/events")
async def get_events(
    after_id: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=2000),
    current: dict = Depends(get_current_integration_client),
    db: AsyncSession = Depends(get_db),
):
    events, has_more = await integration_service.list_events(db, after_id, limit)
    data = [
        {
            "id": e.id,
            "entity_type": e.entity_type,
            "entity_id": str(e.entity_id),
            "action": e.action,
            "payload": e.payload,
            "occurred_at": e.occurred_at.isoformat(),
        }
        for e in events
    ]
    next_after_id = events[-1].id if events else after_id
    return {
        "success": True,
        "data": data,
        "meta": {"count": len(data), "next_after_id": next_after_id, "has_more": has_more},
    }
