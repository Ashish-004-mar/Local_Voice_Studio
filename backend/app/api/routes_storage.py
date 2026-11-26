from fastapi import APIRouter
from ..core.file_manager import file_manager

router = APIRouter(prefix="/api/storage", tags=["Storage"])


@router.get("/integrity")
def get_storage_integrity():
    """Returns non-destructive storage integrity and DB-sync audit."""
    return file_manager.check_storage_integrity()
