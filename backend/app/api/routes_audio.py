import os
import uuid
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel

from ..core.config import STORAGE_DIR, CACHE_DIR, EXPORTS_DIR
from ..audio.service import audio_service

router = APIRouter(prefix="/api/audio", tags=["Audio Studio"])

class WaveformRequest(BaseModel):
    audio_path: str
    num_peaks: int = 200

class TrimRequest(BaseModel):
    audio_path: str
    start_sec: float
    end_sec: float

class InsertSilenceRequest(BaseModel):
    audio_path: str
    at_sec: float
    duration_sec: float

class FadeRequest(BaseModel):
    audio_path: str
    fade_in_sec: float = 0.0
    fade_out_sec: float = 0.0

class NormalizeRequest(BaseModel):
    audio_path: str
    target_peak_db: float = -1.0

class MixRequest(BaseModel):
    voice_path: str
    bgm_path: Optional[str] = None
    sfx_path: Optional[str] = None
    voice_vol: float = 1.0
    bgm_vol: float = 0.25
    sfx_vol: float = 0.5

class ExportRequest(BaseModel):
    audio_path: str
    format: str = "wav"
    sample_rate: int = 48000
    bit_depth: int = 24
    bitrate: str = "320k"
    channels: int = 2
    normalize_lufs: Optional[float] = -14.0
    custom_name: Optional[str] = None

@router.post("/waveform")
def get_waveform(req: WaveformRequest):
    if not os.path.exists(req.audio_path):
        raise HTTPException(status_code=400, detail="Audio file not found")
    peaks = audio_service.get_waveform_peaks(req.audio_path, req.num_peaks)
    return {"peaks": peaks}

@router.post("/trim")
def trim_audio(req: TrimRequest):
    if not os.path.exists(req.audio_path):
        raise HTTPException(status_code=400, detail="Audio file not found")
    out_path = CACHE_DIR / f"trimmed_{uuid.uuid4().hex[:8]}.wav"
    res = audio_service.trim_audio(req.audio_path, str(out_path), req.start_sec, req.end_sec)
    return {"output_path": res, "audio_url": f"/storage/cache/{out_path.name}"}

@router.post("/insert-silence")
def insert_silence(req: InsertSilenceRequest):
    if not os.path.exists(req.audio_path):
        raise HTTPException(status_code=400, detail="Audio file not found")
    out_path = CACHE_DIR / f"silence_{uuid.uuid4().hex[:8]}.wav"
    res = audio_service.insert_silence(req.audio_path, str(out_path), req.at_sec, req.duration_sec)
    return {"output_path": res, "audio_url": f"/storage/cache/{out_path.name}"}

@router.post("/fade")
def apply_fade(req: FadeRequest):
    if not os.path.exists(req.audio_path):
        raise HTTPException(status_code=400, detail="Audio file not found")
    out_path = CACHE_DIR / f"fade_{uuid.uuid4().hex[:8]}.wav"
    res = audio_service.apply_fade(req.audio_path, str(out_path), req.fade_in_sec, req.fade_out_sec)
    return {"output_path": res, "audio_url": f"/storage/cache/{out_path.name}"}

@router.post("/normalize")
def normalize_audio(req: NormalizeRequest):
    if not os.path.exists(req.audio_path):
        raise HTTPException(status_code=400, detail="Audio file not found")
    out_path = CACHE_DIR / f"norm_{uuid.uuid4().hex[:8]}.wav"
    res = audio_service.normalize_audio(req.audio_path, str(out_path), req.target_peak_db)
    return {"output_path": res, "audio_url": f"/storage/cache/{out_path.name}"}

@router.post("/mix")
def mix_audio(req: MixRequest):
    if not os.path.exists(req.voice_path):
        raise HTTPException(status_code=400, detail="Voice track file not found")
    out_path = CACHE_DIR / f"mix_{uuid.uuid4().hex[:8]}.wav"
    res = audio_service.mix_multi_track(
        voice_path=req.voice_path,
        bgm_path=req.bgm_path,
        sfx_path=req.sfx_path,
        voice_vol=req.voice_vol,
        bgm_vol=req.bgm_vol,
        sfx_vol=req.sfx_vol,
        output_path=str(out_path)
    )
    return {"output_path": res, "audio_url": f"/storage/cache/{out_path.name}"}

@router.post("/export")
def export_audio(req: ExportRequest):
    if not os.path.exists(req.audio_path):
        raise HTTPException(status_code=400, detail="Input audio file not found")
    try:
        out_path = audio_service.export_audio(
            input_audio_path=req.audio_path,
            export_format=req.format,
            sample_rate=req.sample_rate,
            bit_depth=req.bit_depth,
            bitrate=req.bitrate,
            channels=req.channels,
            normalize_lufs=req.normalize_lufs,
            output_filename=req.custom_name
        )
        filename = Path(out_path).name
        return {
            "output_path": out_path,
            "filename": filename,
            "download_url": f"/storage/exports/{filename}"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
