from fastapi import FastAPI
from sqlalchemy import text

from app.db.base import engine

app = FastAPI(title="Fuwa AMS API")


@app.get("/health")
async def health_check():
    db_status = "ok"
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
    return {"status": "healthy" if db_status == "ok" else "degraded", "database": db_status}
