import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "backend"))

from app.hardware.detector import hardware_detector

def test_hardware_detection():
    info = hardware_detector.get_hardware_info()
    assert "processor" in info
    assert info["logical_cores"] > 0
    assert info["physical_cores"] > 0
    assert info["total_ram_gb"] > 0
    assert info["operating_mode"] in ["low_memory", "standard", "high_memory"]
    assert info["recommended_threads"] > 0
    print("[PASS] test_hardware_detection")

if __name__ == "__main__":
    test_hardware_detection()
