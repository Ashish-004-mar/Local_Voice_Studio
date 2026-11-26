import sqlite3
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from ..core.config import DATABASE_PATH

logger = logging.getLogger(__name__)

def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DATABASE_PATH, timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn

def init_db():
    """Initializes SQLite database tables and default presets/registries."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # 1. Voices table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS voices (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            language TEXT DEFAULT 'en-us',
            tags TEXT DEFAULT '[]',
            model_engine TEXT NOT NULL,
            reference_audio_path TEXT,
            reference_transcript TEXT DEFAULT '',
            reference_language TEXT DEFAULT 'hi',
            script_type TEXT DEFAULT 'devanagari',
            se_embedding_path TEXT,
            preview_audio_path TEXT,
            sample_rate INTEGER DEFAULT 24000,
            is_built_in INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """)

        # Migration for existing voices table if columns don't exist
        existing_voice_cols = [c["name"] for c in cursor.execute("PRAGMA table_info(voices);").fetchall()]
        if "reference_transcript" not in existing_voice_cols:
            cursor.execute("ALTER TABLE voices ADD COLUMN reference_transcript TEXT DEFAULT '';")
        if "reference_language" not in existing_voice_cols:
            cursor.execute("ALTER TABLE voices ADD COLUMN reference_language TEXT DEFAULT 'hi';")
        if "script_type" not in existing_voice_cols:
            cursor.execute("ALTER TABLE voices ADD COLUMN script_type TEXT DEFAULT 'devanagari';")
        if "optimal_slice_path" not in existing_voice_cols:
            cursor.execute("ALTER TABLE voices ADD COLUMN optimal_slice_path TEXT DEFAULT '';")
        if "similarity_score" not in existing_voice_cols:
            cursor.execute("ALTER TABLE voices ADD COLUMN similarity_score REAL DEFAULT 0.0;")

        # 2. Projects table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            script TEXT DEFAULT '',
            selected_voice_id TEXT,
            selected_model TEXT DEFAULT 'kokoro',
            production_mode TEXT DEFAULT 'ai_cloning',
            recording_id TEXT DEFAULT '',
            language TEXT DEFAULT 'en-us',
            speed REAL DEFAULT 1.0,
            settings_json TEXT DEFAULT '{}',
            assembled_audio_path TEXT,
            assembled_duration REAL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(selected_voice_id) REFERENCES voices(id) ON DELETE SET NULL
        );
        """)

        existing_proj_cols = [c["name"] for c in cursor.execute("PRAGMA table_info(projects);").fetchall()]
        if "production_mode" not in existing_proj_cols:
            cursor.execute("ALTER TABLE projects ADD COLUMN production_mode TEXT DEFAULT 'ai_cloning';")
        if "recording_id" not in existing_proj_cols:
            cursor.execute("ALTER TABLE projects ADD COLUMN recording_id TEXT DEFAULT '';")

        # 3. Segments table (for documentary studio)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS segments (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            segment_order INTEGER NOT NULL,
            chapter_name TEXT DEFAULT '',
            text TEXT NOT NULL,
            word_count INTEGER DEFAULT 0,
            estimated_duration REAL DEFAULT 0.0,
            status TEXT DEFAULT 'pending',
            source_type TEXT DEFAULT 'synthesized',
            original_start REAL DEFAULT 0.0,
            original_end REAL DEFAULT 0.0,
            is_missing INTEGER DEFAULT 0,
            is_recorded INTEGER DEFAULT 0,
            audio_path TEXT,
            duration REAL DEFAULT 0.0,
            pause_after REAL DEFAULT 0.5,
            error_message TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """)

        existing_seg_cols = [c["name"] for c in cursor.execute("PRAGMA table_info(segments);").fetchall()]
        if "source_type" not in existing_seg_cols:
            cursor.execute("ALTER TABLE segments ADD COLUMN source_type TEXT DEFAULT 'synthesized';")
        if "original_start" not in existing_seg_cols:
            cursor.execute("ALTER TABLE segments ADD COLUMN original_start REAL DEFAULT 0.0;")
        if "original_end" not in existing_seg_cols:
            cursor.execute("ALTER TABLE segments ADD COLUMN original_end REAL DEFAULT 0.0;")
        if "is_missing" not in existing_seg_cols:
            cursor.execute("ALTER TABLE segments ADD COLUMN is_missing INTEGER DEFAULT 0;")
        if "is_recorded" not in existing_seg_cols:
            cursor.execute("ALTER TABLE segments ADD COLUMN is_recorded INTEGER DEFAULT 0;")

        # 4. Original Voice Recordings Library table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS recordings (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            language TEXT DEFAULT 'hi',
            original_file_path TEXT NOT NULL,
            processed_file_path TEXT,
            duration REAL DEFAULT 0.0,
            sample_rate INTEGER DEFAULT 22050,
            transcript TEXT DEFAULT '',
            srt_content TEXT DEFAULT '',
            alignment_json TEXT DEFAULT '[]',
            quality_score REAL DEFAULT 0.0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """)

        # 5. Recorded Phrases Library table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS recorded_phrases (
            id TEXT PRIMARY KEY,
            recording_id TEXT NOT NULL,
            phrase_text TEXT NOT NULL,
            audio_path TEXT NOT NULL,
            start_time REAL NOT NULL,
            end_time REAL NOT NULL,
            duration REAL NOT NULL,
            language TEXT DEFAULT 'hi',
            created_at TEXT NOT NULL,
            FOREIGN KEY(recording_id) REFERENCES recordings(id) ON DELETE CASCADE
        );
        """)

        # 4. Speech Generation History table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS generations (
            id TEXT PRIMARY KEY,
            voice_id TEXT,
            voice_name TEXT,
            project_id TEXT,
            segment_id TEXT,
            text TEXT NOT NULL,
            model_used TEXT NOT NULL,
            speed REAL DEFAULT 1.0,
            audio_path TEXT NOT NULL,
            duration REAL DEFAULT 0.0,
            generation_time_ms INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );
        """)

        # 5. Model Registry
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS models_registry (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            display_name TEXT NOT NULL,
            version TEXT NOT NULL,
            engine_type TEXT NOT NULL,
            is_installed INTEGER DEFAULT 0,
            disk_size_mb REAL DEFAULT 0.0,
            license_name TEXT NOT NULL,
            code_license TEXT NOT NULL,
            weights_license TEXT NOT NULL,
            commercial_use_ok INTEGER DEFAULT 0,
            attribution_required INTEGER DEFAULT 1,
            local_path TEXT,
            description TEXT
        );
        """)

        # 6. Documentary Presets
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS presets (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT DEFAULT 'documentary',
            description TEXT DEFAULT '',
            speed REAL DEFAULT 1.0,
            pause_short REAL DEFAULT 0.25,
            pause_normal REAL DEFAULT 0.5,
            pause_long REAL DEFAULT 0.9,
            pause_dramatic REAL DEFAULT 1.4,
            pause_chapter REAL DEFAULT 2.0,
            eq_preset TEXT DEFAULT 'neutral',
            normalize_lufs REAL DEFAULT -14.0,
            is_system INTEGER DEFAULT 1,
            created_at TEXT NOT NULL
        );
        """)

        # 7. Pronunciation Dictionary
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS pronunciations (
            id TEXT PRIMARY KEY,
            word TEXT NOT NULL UNIQUE,
            replacement TEXT NOT NULL,
            voice_id TEXT,
            enabled INTEGER DEFAULT 1,
            notes TEXT DEFAULT ''
        );
        """)

        # 8. Transcriptions History
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS transcriptions (
            id TEXT PRIMARY KEY,
            audio_path TEXT NOT NULL,
            language TEXT,
            text TEXT NOT NULL,
            srt_content TEXT,
            vtt_content TEXT,
            duration REAL,
            created_at TEXT NOT NULL
        );
        """)

        # 9. Persistent Background Jobs Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            job_type TEXT NOT NULL,
            project_id TEXT,
            voice_profile_id TEXT,
            selected_model TEXT,
            input_file_paths TEXT DEFAULT '[]',
            output_file_paths TEXT DEFAULT '[]',
            status TEXT NOT NULL DEFAULT 'queued',
            progress REAL DEFAULT 0.0,
            current_stage TEXT DEFAULT '',
            current_segment INTEGER DEFAULT 0,
            total_segments INTEGER DEFAULT 0,
            start_timestamp TEXT NOT NULL,
            last_update_timestamp TEXT NOT NULL,
            completion_timestamp TEXT,
            error_info TEXT,
            checkpoint_info TEXT DEFAULT '{}',
            cancellation_state INTEGER DEFAULT 0,
            idempotency_key TEXT,
            result_json TEXT DEFAULT '{}'
        );
        """)

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_type ON jobs(job_type);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_idempotency ON jobs(idempotency_key);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_project ON jobs(project_id);")

        # Centralized Managed Files Registry
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS managed_files (
            id TEXT PRIMARY KEY,
            owner_type TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            original_filename TEXT NOT NULL,
            stored_filename TEXT NOT NULL,
            relative_path TEXT NOT NULL,
            category TEXT NOT NULL,
            mime_type TEXT DEFAULT 'application/octet-stream',
            size_bytes INTEGER DEFAULT 0,
            sha256 TEXT,
            job_id TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_mf_owner ON managed_files(owner_type, owner_id);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_mf_path ON managed_files(relative_path);")

        # Mark in-flight jobs as interrupted on server startup
        now = datetime.now().isoformat()
        cursor.execute("""
        UPDATE jobs
        SET status = 'interrupted',
            error_info = 'Process interrupted by application restart. Checkpoints preserved.',
            last_update_timestamp = ?
        WHERE status IN ('running', 'processing', 'loading_model', 'preparing', 'cancellation_requested');
        """, (now,))

        conn.commit()

        # Seed System Presets
        seed_system_presets(cursor)
        # Seed Model Registry Information
        seed_model_registry(cursor)
        conn.commit()
        logger.info("Database initialized successfully.")

def seed_system_presets(cursor: sqlite3.Cursor):
    now = datetime.now().isoformat()
    presets_data = [
        ("preset_hindi_doc_m", "Hindi Documentary — Male", "Deep, serious investigative narration in native Hindi (Kabir).", 0.95, 0.3, 0.6, 1.1, 1.6, 2.2, "warm_presence", -14.0),
        ("preset_hindi_doc_f", "Hindi Documentary — Female", "Expressive, clear narrative pacing for Hindi documentaries (Priya).", 0.94, 0.3, 0.55, 1.0, 1.5, 2.0, "bright_clarity", -14.0),
        ("preset_indian_en_m", "Indian English Documentary — Male", "Professional broadcast Indian English narration (Arjun).", 0.98, 0.25, 0.5, 0.9, 1.4, 2.0, "broadcast_punch", -14.0),
        ("preset_indian_en_f", "Indian English Documentary — Female", "Crisp, articulate Indian English presenter voice (Neha).", 1.0, 0.2, 0.45, 0.8, 1.3, 1.8, "clarity_broadcast", -14.0),
        ("preset_mixed_narration", "Hindi-English Mixed Narration", "Code-switched documentary pacing for contemporary Indian channels.", 0.96, 0.25, 0.5, 0.9, 1.4, 2.0, "warm_presence", -14.0),
        ("preset_investigative", "Serious Investigative Narration", "Gripping, assertive journalism-style pacing with punchy emphasis.", 1.02, 0.2, 0.45, 0.8, 1.3, 1.8, "broadcast_punch", -13.5),
        ("preset_cinematic", "Cinematic Historical Narration", "High-impact, measured pacing for epic, historical, and visual storytelling.", 0.92, 0.35, 0.7, 1.2, 1.8, 2.5, "cinematic_wide", -14.0),
        ("preset_educational", "Calm Educational Narration", "Clear, energetic, and engaging pacing for science, tech, and explainer videos.", 1.04, 0.2, 0.4, 0.7, 1.0, 1.5, "bright_clarity", -14.0),
        ("preset_mystery", "Dramatic Mystery Narration", "Deliberate, suspenseful delivery with long tension-building pauses for true crime.", 0.88, 0.35, 0.8, 1.4, 2.0, 2.8, "deep_bass_presence", -15.0),
        ("preset_news", "Professional News Narration", "Authoritative, fast, crisp tempo for breaking updates and current affairs.", 1.08, 0.15, 0.35, 0.6, 0.9, 1.4, "clarity_high", -14.0)
    ]
    for p in presets_data:
        cursor.execute("""
        INSERT OR REPLACE INTO presets (id, name, description, speed, pause_short, pause_normal, pause_long, pause_dramatic, pause_chapter, eq_preset, normalize_lufs, is_system, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?);
        """, (p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8], p[9], p[10], now))

def seed_model_registry(cursor: sqlite3.Cursor):
    models = [
        (
            "kokoro_82m",
            "Kokoro-82M",
            "Kokoro 82M Fast CPU Engine",
            "v1.0",
            "tts",
            1,
            85.0,
            "Apache 2.0",
            "Apache 2.0",
            "Apache 2.0",
            1,
            0,
            "models/kokoro/kokoro-v1.0.onnx",
            "State-of-the-art ultra-lightweight TTS engine with 54 studio narrator voices, 24kHz output, and real-time generation on CPU. Apache 2.0 commercial friendly."
        ),
        (
            "openvoice_v2",
            "OpenVoice V2",
            "OpenVoice Tone Color Converter",
            "v2",
            "voice_cloning",
            1,
            120.0,
            "MIT (Code) / Creative Commons Attribution (Weights)",
            "MIT",
            "CC-BY-4.0",
            1,
            1,
            "models/openvoice/checkpoints/converter/checkpoint.pth",
            "Reference-audio voice cloning engine. Extracts speaker tone color from a recorded voice sample and applies it to any synthesized narration."
        ),
        (
            "piper_hindi",
            "Piper Hindi ONNX",
            "Piper Hindi Fast Neural TTS",
            "v1.0",
            "tts",
            1,
            190.0,
            "MIT",
            "MIT",
            "MIT",
            1,
            0,
            "models/piper/hi/hi_IN",
            "Ultra-fast CPU-native Hindi neural voices (Pratham, Rohan, Priyamvada). Zero slurring, ~10x faster than real-time on CPU."
        ),
        (
            "indicf5",
            "IndicF5",
            "AI4Bharat IndicF5 Zero-Shot Voice Cloner",
            "v1.0",
            "voice_cloning",
            1,
            1340.0,
            "MIT / CC-BY-4.0",
            "MIT",
            "CC-BY-4.0",
            1,
            1,
            "models/indicf5/model.safetensors",
            "Native Indian zero-shot voice cloning trained on 1,417h of Indian speech (Hindi, Indian English & 10+ Indian languages) for realistic human-like cloning."
        ),
        (
            "whisper_tiny",
            "Whisper Tiny",
            "OpenAI Whisper Tiny Engine",
            "v3",
            "transcription",
            1,
            75.0,
            "MIT",
            "MIT",
            "MIT",
            1,
            0,
            "models/whisper/tiny",
            "High-speed offline speech-to-text transcription engine. Transcribes audio and generates precise word-level SRT and VTT subtitles locally."
        ),
        (
            "whisper_small",
            "Whisper Small INT8",
            "Faster-Whisper Small INT8 (Multilingual)",
            "v3",
            "transcription",
            1,
            465.0,
            "MIT",
            "MIT",
            "MIT",
            1,
            0,
            "models/whisper/small/model.bin",
            "Balanced INT8 CPU multilingual ASR engine with strong Hindi, Indian English, and Hinglish transcription accuracy."
        ),
        (
            "whisper_large_v3_turbo",
            "Whisper Large-v3-Turbo INT8",
            "Faster-Whisper Large-v3-Turbo INT8",
            "v3-turbo",
            "transcription",
            1,
            1542.0,
            "MIT",
            "MIT",
            "MIT",
            1,
            0,
            "models/whisper/large-v3-turbo/model.bin",
            "High-accuracy 809M multilingual ASR engine (sequential INT8 CPU mode)."
        ),
        (
            "indicconformer_hi",
            "IndicConformer Hindi",
            "AI4Bharat IndicConformer Hindi ONNX",
            "120m-onnx",
            "transcription",
            1,
            470.0,
            "MIT",
            "MIT",
            "MIT",
            1,
            0,
            "models/indicconformer/hi/model.onnx",
            "Monolingual Hindi Conformer ASR running natively on ONNX Runtime CPU for strict Devanagari transcription."
        )
    ]
    for m in models:
        cursor.execute("""
        INSERT OR REPLACE INTO models_registry (id, name, display_name, version, engine_type, is_installed, disk_size_mb, license_name, code_license, weights_license, commercial_use_ok, attribution_required, local_path, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, m)
