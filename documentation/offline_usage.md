# Offline Usage & Privacy Guide

## Complete Air-Gapped Operation

Local Voice Studio is engineered from the ground up to operate completely offline after initial installation.

---

## What Does "API-Free" Mean?

Unlike commercial TTS platforms:
- **No API Keys:** You never need an ElevenLabs, OpenAI, Google Cloud, or Azure API key.
- **No Remote Calls:** Text scripts, audio files, and microphone recordings never leave your machine.
- **No Per-Character Pricing:** You can generate unlimited long-form documentary narrations without worrying about token quotas or subscription tiers.
- **Localhost Only:** The only network communication is internal HTTP communication between your browser and the local FastAPI server (`http://127.0.0.1:8000`).

---

## Verifying Offline Operation

You can test offline operation at any time:
1. Turn off your Wi-Fi or unplug your Ethernet cable.
2. Launch **`start.bat`**.
3. The studio loads, records audio, clones voices, segments scripts, and exports audio files with zero internet connectivity.

---

## Local Data Retention & Privacy

All application assets are stored inside the project folder:
- `storage/recordings/` - User microphone recordings and uploaded reference voice samples.
- `storage/voice_profiles/` - Extracted 256-dimensional speaker embeddings (`se.pth`).
- `storage/projects/` - Scripts, chapters, and assembled master audio files.
- `storage/generated_audio/` - Individual segment audio clips and TTS history.
- `storage/exports/` - Final broadcast-ready WAV and MP3 deliverables.
- `storage/local_voice_studio.db` - SQLite database storing project metadata.

### Deleting Data
- You have complete control over all data.
- Deleting a voice profile from the **Voice Library** removes the profile from your database while leaving previously exported project files intact.
