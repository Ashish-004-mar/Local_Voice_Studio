from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
import uuid
from ..database.db import get_db_connection

router = APIRouter(prefix="/api/pronunciations", tags=["Pronunciations"])

class PronunciationRequest(BaseModel):
    word: str
    replacement: str
    voice_id: Optional[str] = None
    enabled: int = 1
    notes: Optional[str] = ""

@router.get("")
def list_pronunciations():
    with get_db_connection() as conn:
        rows = conn.execute("SELECT * FROM pronunciations ORDER BY word ASC;").fetchall()
        return [dict(r) for r in rows]

@router.post("")
def add_pronunciation(req: PronunciationRequest):
    p_id = f"pron_{uuid.uuid4().hex[:8]}"
    with get_db_connection() as conn:
        try:
            conn.execute("""
            INSERT INTO pronunciations (id, word, replacement, voice_id, enabled, notes)
            VALUES (?, ?, ?, ?, ?, ?);
            """, (p_id, req.word.strip(), req.replacement.strip(), req.voice_id, req.enabled, req.notes))
            conn.commit()
            return {"id": p_id, "word": req.word, "replacement": req.replacement}
        except Exception as e:
            raise HTTPException(status_code=400, detail="Word already exists in pronunciation dictionary")

@router.delete("/{pron_id}")
def delete_pronunciation(pron_id: str):
    with get_db_connection() as conn:
        conn.execute("DELETE FROM pronunciations WHERE id = ?;", (pron_id,))
        conn.commit()
        return {"status": "success"}
