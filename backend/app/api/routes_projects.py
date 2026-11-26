from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any

from ..projects.service import project_service

router = APIRouter(prefix="/api/projects", tags=["Projects"])

class CreateProjectRequest(BaseModel):
    title: str
    script: str = ""
    selected_voice_id: Optional[str] = "af_heart"
    selected_model: str = "kokoro"
    production_mode: str = "ai_cloning"
    recording_id: Optional[str] = ""
    language: str = "en-us"
    speed: float = 1.0
    settings: Optional[Dict[str, Any]] = None

class UpdateProjectRequest(BaseModel):
    title: Optional[str] = None
    script: Optional[str] = None
    selected_voice_id: Optional[str] = None
    production_mode: Optional[str] = None
    recording_id: Optional[str] = None
    speed: Optional[float] = None
    settings: Optional[Dict[str, Any]] = None

@router.get("")
def list_projects():
    return project_service.list_projects()

@router.post("")
def create_project(req: CreateProjectRequest):
    return project_service.create_project(
        title=req.title,
        script=req.script,
        selected_voice_id=req.selected_voice_id,
        selected_model=req.selected_model,
        production_mode=req.production_mode,
        recording_id=req.recording_id or "",
        language=req.language,
        speed=req.speed,
        settings=req.settings
    )

@router.get("/{project_id}")
def get_project(project_id: str):
    p = project_service.get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    return p

@router.put("/{project_id}")
def update_project(project_id: str, req: UpdateProjectRequest):
    p = project_service.update_project(
        project_id=project_id,
        title=req.title,
        script=req.script,
        selected_voice_id=req.selected_voice_id,
        speed=req.speed,
        settings=req.settings
    )
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    return p

@router.post("/{project_id}/duplicate")
def duplicate_project(project_id: str):
    new_p = project_service.duplicate_project(project_id)
    if not new_p:
        raise HTTPException(status_code=404, detail="Project not found")
    return new_p

@router.delete("/{project_id}")
def delete_project(project_id: str):
    success = project_service.delete_project(project_id)
    return {"status": "success", "deleted": success}
