from fastapi import APIRouter
from ..hardware.detector import hardware_detector

router = APIRouter(prefix="/api/hardware", tags=["Hardware"])

@router.get("")
def get_hardware_info():
    return hardware_detector.get_hardware_info()
