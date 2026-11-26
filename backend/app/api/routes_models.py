from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from ..database.db import get_db_connection
from ..engines.manager import engine_manager

router = APIRouter(prefix="/api/models", tags=["Models"])

@router.get("")
def list_models():
    with get_db_connection() as conn:
        rows = conn.execute("SELECT * FROM models_registry;").fetchall()
        return [dict(r) for r in rows]

@router.get("/status")
def get_engine_status():
    return engine_manager.get_status()

@router.post("/{engine_name}/load")
def load_engine(engine_name: str):
    try:
        engine_manager.load_engine(engine_name)
        return {"status": "success", "engine": engine_name, "message": f"{engine_name} loaded"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/{engine_name}/unload")
def unload_engine(engine_name: str):
    try:
        engine_manager.unload_engine(engine_name)
        return {"status": "success", "engine": engine_name, "message": f"{engine_name} unloaded"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
