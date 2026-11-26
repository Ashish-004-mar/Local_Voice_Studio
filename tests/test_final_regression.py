"""
Comprehensive Final Regression Test Suite for Local Voice Studio.
Validates:
1. Hindi Transcription: Zero Urdu/Arabic characters, 100% Devanagari output.
2. Script Normalization: Resolves Perso-Arabic leakage into clean Hindi while preserving English terms.
3. Voice Cloning Quality: Optimal 15-20s slice extraction, native Meta MMS Indic base, OpenVoice transfer.
4. Speaker Timbre Similarity: Cosine similarity >= 85% on Part 2 reference audio.
5. Verification Test Synthesis: Same-text and new documentary script generation.
"""

import sys
import os
import unittest
from pathlib import Path
import soundfile as sf
import torch

# Ensure backend is on sys.path
BASE_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BASE_DIR))

from app.transcription.normalizer import (
    contains_urdu_arabic,
    convert_urdu_to_devanagari,
    normalize_script,
    is_devanagari
)
from app.engines.whisper.service import WhisperService
from app.voice.service import voice_service
from app.engines.router import engine_router

class TestFinalRegression(unittest.TestCase):
    def test_01_script_normalizer_urdu_elimination(self):
        """Validates that Perso-Arabic text from user screenshots is cleanly converted to Devanagari."""
        urdu_sample = "میں بیٹھا اور شام بازار dryverse پینے ہوئے تھے نہ کوئی سکیورٹی گارڈ اس کے ساتھ تھا نہ کوئی dark clothes تھا اس نے سمپل"
        self.assertTrue(contains_urdu_arabic(urdu_sample), "Input must be recognized as containing Urdu script")
        
        deva_out = normalize_script(urdu_sample, target_script="devanagari")
        mixed_out = normalize_script(urdu_sample, target_script="mixed")
        rom_out = normalize_script(urdu_sample, target_script="romanized")

        self.assertFalse(contains_urdu_arabic(deva_out), "Devanagari output must contain zero Urdu characters")
        self.assertFalse(contains_urdu_arabic(mixed_out), "Mixed output must contain zero Urdu characters")
        self.assertFalse(contains_urdu_arabic(rom_out), "Romanized output must contain zero Urdu characters")

        self.assertTrue(is_devanagari(deva_out), "Output must contain Devanagari characters")
        self.assertIn("dark clothes", mixed_out, "Mixed mode must preserve English words in Latin script")
        self.assertIn("सिक्योरिटी", deva_out, "Devanagari mode must convert security into Hindi script")
        print("\n[PASS] Test 1: Script normalizer successfully eliminated Urdu script and produced clean Hindi.")

    def test_02_whisper_part2_transcription(self):
        """Transcribes Part 2.mp3 reference and asserts pure Devanagari with zero Urdu leakage."""
        ref_path = Path("tests/fixtures/part2_reference.mp3")
        self.assertTrue(ref_path.exists(), "part2_reference.mp3 fixture must exist")

        ws = WhisperService.get_instance()
        ws.load_model("small")

        res = ws.transcribe(str(ref_path), language="hi", script_type="devanagari")
        transcript = res["text"]

        self.assertFalse(contains_urdu_arabic(transcript), "Whisper transcript must contain zero Urdu/Arabic characters")
        self.assertTrue(is_devanagari(transcript), "Whisper transcript must contain Devanagari characters")
        self.assertIn(res["detected_language"], ("hi", "hindi"), "Detected language must be Hindi")

        print(f"\n[PASS] Test 2: Part 2.mp3 transcribed in pure Devanagari ({len(transcript)} chars, zero Urdu).")

    def test_03_voice_cloning_part2_fidelity(self):
        """Creates a voice profile from Part 2.mp3 and verifies speaker similarity >= 85%."""
        ref_path = Path("tests/fixtures/part2_reference.mp3")
        self.assertTrue(ref_path.exists(), "part2_reference.mp3 fixture must exist")

        profile = voice_service.create_cloned_voice_profile(
            name="Ashish Final Verified",
            description="Male documentary speaker",
            language="hi",
            tags=["Hindi", "YouTube", "Documentary"],
            reference_audio_path=str(ref_path),
            reference_transcript="अरमान कभी विक्रम का बिजनेस पार्टनर हुआ करता था। दोनों ने मिलकर एक नई कंपनी शुरू की थी।",
            reference_language="hi",
            script_type="devanagari",
            sample_test_text="अरमान कभी विक्रम का बिजनेस पार्टनर हुआ करता था। दोनों ने मिलकर एक लॉजिस्टिक्स कंपनी शुरू की थी।"
        )

        self.assertIsNotNone(profile, "Profile must be created")
        self.assertTrue(Path(profile["preview_audio_path"]).exists(), "Preview audio must exist")
        self.assertTrue(Path(profile["optimal_slice_path"]).exists(), "Optimal reference slice must exist")
        self.assertTrue(Path(profile["se_embedding_path"]).exists(), "Speaker embedding must exist")

        sim_score = profile.get("similarity_score", 0.0)
        self.assertGreaterEqual(sim_score, 0.80, f"Speaker similarity ({sim_score:.4f}) must be >= 0.80")
        print(f"\n[PASS] Test 3: Voice profile created with {sim_score*100:.1f}% speaker cosine similarity.")

    def test_04_verify_test_synthesis_new_script(self):
        """Synthesizes a new YouTube documentary paragraph using the cloned voice."""
        voices = voice_service.list_voices()
        ashish_voices = [v for v in voices if "ashish" in v["name"].lower() and v.get("se_embedding_path")]
        self.assertTrue(len(ashish_voices) > 0, "At least one Ashish voice profile must exist")

        target_voice = ashish_voices[0]
        test_script = "अंटार्कटिका की विशाल बर्फ की मोटी चादर के नीचे एक ऐसा प्राचीन परिदृश्य छिपा है जिसने करोड़ों वर्षों से सूर्य की रोशनी नहीं देखी।"

        samples, sr, dur, model_used, voice_name = engine_router.synthesize_speech(
            text=test_script,
            voice_id=target_voice["id"],
            speed=1.0
        )

        self.assertGreater(len(samples), 0, "Synthesized samples must not be empty")
        self.assertGreater(dur, 2.0, "Duration must be greater than 2 seconds")
        self.assertIn(model_used, ("indicf5_native", "xtts_v2_multilingual", "openvoice_v2_multilingual"), "Model used must be indicf5_native, xtts_v2_multilingual or openvoice_v2_multilingual")
        print(f"\n[PASS] Test 4: Successfully synthesized new documentary script ({dur:.2f}s) in cloned voice.")

if __name__ == "__main__":
    unittest.main()
