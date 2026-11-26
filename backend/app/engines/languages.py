"""
Centralized Multilingual Language Registry and Engine Router.
Maps supported languages, native scripts, available built-in voices,
compatible TTS/ASR engines, and voice-cloning capabilities.
"""

from typing import Dict, List, Any, Optional

LANGUAGE_REGISTRY: Dict[str, Dict[str, Any]] = {
    "hi": {
        "code": "hi",
        "name": "Hindi",
        "native_name": "हिन्दी",
        "script": "Devanagari",
        "default_voice": "hm_omega",
        "tts_engines": ["kokoro", "indic_tts", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "piper_hi_pratham", "name": "Pratham (Hindi Male - Crisp Documentary)", "gender": "male", "accent": "Hindi", "category": "Documentary / Serious", "engine": "piper"},
            {"id": "piper_hi_rohan", "name": "Rohan (Hindi Male - Natural Storyteller)", "gender": "male", "accent": "Hindi", "category": "Conversational / Story", "engine": "piper"},
            {"id": "piper_hi_priyamvada", "name": "Priyamvada (Hindi Female - Clear Documentary)", "gender": "female", "accent": "Hindi", "category": "Documentary / News", "engine": "piper"},
            {"id": "hm_omega", "name": "Kabir (Hindi Male - Deep Documentary)", "gender": "male", "accent": "Hindi", "category": "Documentary / Serious", "engine": "piper"},
            {"id": "hm_psi", "name": "Rohan Classic (Hindi Male - Conversational)", "gender": "male", "accent": "Hindi", "category": "Conversational / Story", "engine": "piper"},
            {"id": "hf_alpha", "name": "Priya (Hindi Female - Clear Documentary)", "gender": "female", "accent": "Hindi", "category": "Documentary / News", "engine": "piper"},
            {"id": "hf_beta", "name": "Ananya (Hindi Female - Warm Storyteller)", "gender": "female", "accent": "Hindi", "category": "Warm / Storytelling", "engine": "piper"},
            {"id": "mms_hi_doc", "name": "Devanagari Native Narrator (MMS VITS)", "gender": "male", "accent": "Hindi", "category": "Broadcast Native", "engine": "indic_tts"}
        ]
    },
    "en-in": {
        "code": "en-in",
        "name": "English (India)",
        "native_name": "Indian English",
        "script": "Latin",
        "default_voice": "in_arjun",
        "tts_engines": ["kokoro", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "in_arjun", "name": "Arjun (Indian English Male - Presenter)", "gender": "male", "accent": "Indian English", "category": "Documentary / Presenter", "engine": "kokoro", "kokoro_voice": "hm_omega"},
            {"id": "in_dev", "name": "Dev (Indian English Male - Deep Documentary)", "gender": "male", "accent": "Indian English", "category": "Deep / Investigative", "engine": "kokoro", "kokoro_voice": "hm_psi"},
            {"id": "in_neha", "name": "Neha (Indian English Female - Studio Host)", "gender": "female", "accent": "Indian English", "category": "Professional / News", "engine": "kokoro", "kokoro_voice": "hf_alpha"},
            {"id": "in_pooja", "name": "Pooja (Indian English Female - Calm Narrator)", "gender": "female", "accent": "Indian English", "category": "Calm / Storytelling", "engine": "kokoro", "kokoro_voice": "hf_beta"}
        ]
    },
    "en-us": {
        "code": "en-us",
        "name": "English (United States)",
        "native_name": "American English",
        "script": "Latin",
        "default_voice": "af_heart",
        "tts_engines": ["kokoro", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "af_heart", "name": "Heart (Premium American Narrator)", "gender": "female", "accent": "American", "category": "Documentary / Storytelling", "engine": "kokoro"},
            {"id": "am_adam", "name": "Adam (Deep American Documentary)", "gender": "male", "accent": "American", "category": "Documentary / Deep", "engine": "kokoro"},
            {"id": "am_michael", "name": "Michael (Authoritative Voice)", "gender": "male", "accent": "American", "category": "News / Authority", "engine": "kokoro"},
            {"id": "af_sarah", "name": "Sarah (Professional Documentary)", "gender": "female", "accent": "American", "category": "Documentary / News", "engine": "kokoro"}
        ]
    },
    "en-gb": {
        "code": "en-gb",
        "name": "English (United Kingdom)",
        "native_name": "British English",
        "script": "Latin",
        "default_voice": "bf_emma",
        "tts_engines": ["kokoro", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "bf_emma", "name": "Emma (BBC Documentary Style)", "gender": "female", "accent": "British", "category": "Documentary / BBC", "engine": "kokoro"},
            {"id": "bm_george", "name": "George (Classic British Documentary)", "gender": "male", "accent": "British", "category": "Nature / Historical Doc", "engine": "kokoro"}
        ]
    },
    "bn": {
        "code": "bn",
        "name": "Bengali",
        "native_name": "বাংলা",
        "script": "Bengali",
        "default_voice": "mms_bn_doc",
        "tts_engines": ["indic_tts", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "mms_bn_doc", "name": "Anirban (Bengali Native Narrator)", "gender": "male", "accent": "Bengali", "category": "Native Documentary", "engine": "indic_tts"}
        ]
    },
    "mr": {
        "code": "mr",
        "name": "Marathi",
        "native_name": "मराठी",
        "script": "Devanagari",
        "default_voice": "mms_mr_doc",
        "tts_engines": ["indic_tts", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "mms_mr_doc", "name": "Shivaji (Marathi Native Narrator)", "gender": "male", "accent": "Marathi", "category": "Native Documentary", "engine": "indic_tts"}
        ]
    },
    "ta": {
        "code": "ta",
        "name": "Tamil",
        "native_name": "தமிழ்",
        "script": "Tamil",
        "default_voice": "mms_ta_doc",
        "tts_engines": ["indic_tts", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "mms_ta_doc", "name": "Karthik (Tamil Native Narrator)", "gender": "male", "accent": "Tamil", "category": "Native Documentary", "engine": "indic_tts"}
        ]
    },
    "te": {
        "code": "te",
        "name": "Telugu",
        "native_name": "తెలుగు",
        "script": "Telugu",
        "default_voice": "mms_te_doc",
        "tts_engines": ["indic_tts", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "mms_te_doc", "name": "Suresh (Telugu Native Narrator)", "gender": "male", "accent": "Telugu", "category": "Native Documentary", "engine": "indic_tts"}
        ]
    },
    "gu": {
        "code": "gu",
        "name": "Gujarati",
        "native_name": "ગુજરાતી",
        "script": "Gujarati",
        "default_voice": "mms_gu_doc",
        "tts_engines": ["indic_tts", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "mms_gu_doc", "name": "Jayesh (Gujarati Native Narrator)", "gender": "male", "accent": "Gujarati", "category": "Native Documentary", "engine": "indic_tts"}
        ]
    },
    "pa": {
        "code": "pa",
        "name": "Punjabi",
        "native_name": "ਪੰਜਾਬੀ",
        "script": "Gurmukhi",
        "default_voice": "mms_pa_doc",
        "tts_engines": ["indic_tts", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "mms_pa_doc", "name": "Harpreet (Punjabi Native Narrator)", "gender": "male", "accent": "Punjabi", "category": "Native Documentary", "engine": "indic_tts"}
        ]
    },
    "kn": {
        "code": "kn",
        "name": "Kannada",
        "native_name": "ಕನ್ನಡ",
        "script": "Kannada",
        "default_voice": "mms_kn_doc",
        "tts_engines": ["indic_tts", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "mms_kn_doc", "name": "Raghav (Kannada Native Narrator)", "gender": "male", "accent": "Kannada", "category": "Native Documentary", "engine": "indic_tts"}
        ]
    },
    "ml": {
        "code": "ml",
        "name": "Malayalam",
        "native_name": "മലയാളം",
        "script": "Malayalam",
        "default_voice": "mms_ml_doc",
        "tts_engines": ["indic_tts", "openvoice_v2"],
        "asr_engines": ["whisper"],
        "supports_voice_cloning": True,
        "cross_language_cloning": True,
        "voices": [
            {"id": "mms_ml_doc", "name": "Manoj (Malayalam Native Narrator)", "gender": "male", "accent": "Malayalam", "category": "Native Documentary", "engine": "indic_tts"}
        ]
    }
}

class LanguageRegistry:
    @staticmethod
    def list_languages() -> List[Dict[str, Any]]:
        return list(LANGUAGE_REGISTRY.values())

    @staticmethod
    def get_language(code: str) -> Optional[Dict[str, Any]]:
        return LANGUAGE_REGISTRY.get(code.lower())

    @staticmethod
    def get_voices_for_language(code: str) -> List[Dict[str, Any]]:
        entry = LANGUAGE_REGISTRY.get(code.lower())
        return entry.get("voices", []) if entry else []

    @staticmethod
    def get_all_voices() -> List[Dict[str, Any]]:
        all_voices = []
        for lang_code, data in LANGUAGE_REGISTRY.items():
            for v in data.get("voices", []):
                v_copy = dict(v)
                v_copy["language"] = lang_code
                v_copy["language_name"] = data["name"]
                all_voices.append(v_copy)
        return all_voices
