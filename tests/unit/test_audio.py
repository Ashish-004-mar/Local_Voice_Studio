import sys
import numpy as np
import soundfile as sf
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "backend"))

from app.audio.service import audio_service

def test_audio_processing(tmp_path=None):
    # Generate 2 seconds of test tone
    sr = 24000
    t = np.linspace(0, 2.0, int(sr * 2.0))
    tone = (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)

    test_wav = Path("test_audio_unit.wav")
    sf.write(str(test_wav), tone, sr)

    try:
        # Test 1: Waveform Peaks
        peaks = audio_service.get_waveform_peaks(str(test_wav), num_peaks=50)
        assert len(peaks) == 50
        assert max(peaks) > 0.0

        # Test 2: Trim
        trimmed_wav = Path("test_trimmed.wav")
        audio_service.trim_audio(str(test_wav), str(trimmed_wav), 0.5, 1.5)
        info_trim = sf.info(str(trimmed_wav))
        assert abs(info_trim.duration - 1.0) < 0.05

        # Test 3: Insert Silence
        silence_wav = Path("test_silence.wav")
        audio_service.insert_silence(str(test_wav), str(silence_wav), at_sec=1.0, duration_sec=0.5)
        info_silence = sf.info(str(silence_wav))
        assert abs(info_silence.duration - 2.5) < 0.05

        # Test 4: Peak Normalization
        norm_wav = Path("test_norm.wav")
        audio_service.normalize_audio(str(test_wav), str(norm_wav), target_peak_db=-3.0)
        y_norm, _ = sf.read(str(norm_wav))
        peak = np.max(np.abs(y_norm))
        expected_peak = 10.0 ** (-3.0 / 20.0)
        assert abs(peak - expected_peak) < 0.05

        print("[PASS] test_audio_processing")
    finally:
        for p in [test_wav, Path("test_trimmed.wav"), Path("test_silence.wav"), Path("test_norm.wav")]:
            if p.exists():
                p.unlink()

if __name__ == "__main__":
    test_audio_processing()
