import platform
import psutil
import os
import shutil
from typing import Dict, Any
from ..core.config import STORAGE_DIR

class HardwareDetector:
    @staticmethod
    def get_hardware_info() -> Dict[str, Any]:
        """Detects processor, RAM, disk space, and assigns an optimized operating mode."""
        cpu_count = psutil.cpu_count(logical=True) or 4
        physical_cores = psutil.cpu_count(logical=False) or (cpu_count // 2)
        
        mem = psutil.virtual_memory()
        total_ram_gb = round(mem.total / (1024 ** 3), 2)
        avail_ram_gb = round(mem.available / (1024 ** 3), 2)
        
        disk = shutil.disk_usage(STORAGE_DIR)
        disk_free_gb = round(disk.free / (1024 ** 3), 2)
        disk_total_gb = round(disk.total / (1024 ** 3), 2)
        
        # Determine Operating Mode based on physical memory
        if total_ram_gb < 10.0:
            operating_mode = "low_memory"
            mode_description = "Low-Memory Mode (~8GB): Unloads idle models, limits background concurrency, conservative thread usage."
            max_recommended_threads = min(4, cpu_count)
            concurrency_limit = 1
        elif total_ram_gb <= 24.0:
            operating_mode = "standard"
            mode_description = "Standard Mode (16GB): Sequential documentary chunking, fast in-memory voice cloning, balanced threads."
            max_recommended_threads = min(8, cpu_count)
            concurrency_limit = 1
        else:
            operating_mode = "high_memory"
            mode_description = "High-Memory Mode (32GB+): Persistent cached models, parallel segment processing, maximum CPU throughput."
            max_recommended_threads = cpu_count
            concurrency_limit = 2

        processor_name = platform.processor() or platform.machine()
        # On Windows, try querying environment or registry for CPU name
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            processor_name = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
            winreg.CloseKey(key)
        except Exception:
            pass

        return {
            "os": f"{platform.system()} {platform.release()} ({platform.architecture()[0]})",
            "processor": processor_name,
            "logical_cores": cpu_count,
            "physical_cores": physical_cores,
            "total_ram_gb": total_ram_gb,
            "available_ram_gb": avail_ram_gb,
            "ram_percent_used": mem.percent,
            "disk_free_gb": disk_free_gb,
            "disk_total_gb": disk_total_gb,
            "operating_mode": operating_mode,
            "mode_description": mode_description,
            "recommended_threads": max_recommended_threads,
            "concurrency_limit": concurrency_limit
        }

hardware_detector = HardwareDetector()
