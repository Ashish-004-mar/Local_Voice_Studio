# Model Compatibility and Licensing Report

## Executive Summary

Local Voice Studio enforces strict licensing transparency. Pretrained weights and model architectures have distinct legal licenses. This report provides a complete compliance manifest for every model bundled or utilized in this software, with particular attention to commercial monetization on YouTube.

---

## Model License Manifest

| Model Name | Version | Source Repository | Code License | Weights License | Commercial Use / YouTube Monetization | Attribution Required | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Kokoro-82M (Multilingual)** | v1.0 | [hexgrad/Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Apache 2.0 | Apache 2.0 | **APPROVED** (Fully Permitted) | No mandatory attribution required | Permissive open-source license. Powers both Global English and native Hindi (`Kabir`, `Rohan`, `Priya`, `Ananya`) & Indian English (`Arjun`, `Dev`, `Neha`, `Pooja`). Audio can be commercially monetized on YouTube royalty-free. |
| **OpenVoice V2** | v2 | [myshell-ai/OpenVoice](https://github.com/myshell-ai/OpenVoice) | MIT License | Creative Commons Attribution 4.0 (CC-BY-4.0) | **APPROVED WITH ATTRIBUTION** | Yes ("Voice cloning powered by OpenVoice / MyShell") | Pretrained converter weights are published under CC-BY-4.0. Monetized YouTube content is permitted provided standard attribution is included in description. |
| **Meta MMS Indic TTS** | v1 | [facebook/mms-tts](https://huggingface.co/facebook/mms-tts-hin) | MIT License | CC-BY-NC 4.0 / VITS | Research & Non-commercial fallback | Recommended | Native regional Indian language synthesis (Bengali, Marathi, Tamil, Telugu, Gujarati, Punjabi). |
| **Whisper (Base / Small)** | v3 | [Systran/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT License | MIT License | **APPROVED** (Fully Permitted) | No mandatory attribution | Multilingual ASR engine published by OpenAI and Systran under permissive MIT terms. |
| **FFmpeg** | 9.0.2 | [Gyan.dev Codex FFmpeg](https://www.gyan.dev/ffmpeg/builds/) | LGPL / GPL v3 | Binary Executable | **APPROVED** | Notice included in documentation | Standard multimedia utility used as an external standalone subprocess. |

---

## YouTube Monetization Guidelines

### 1. Generating Audio with Built-in Kokoro Voices
- Voices: `af_heart`, `am_adam`, `bf_emma`, `bm_george`, etc.
- **License Status:** Apache 2.0.
- **Monetization:** You own 100% of the speech audio you create. Commercial use on YouTube, Patreon, Spotify, and commercial video distribution is unrestricted.

### 2. Generating Audio with Cloned Voices (OpenVoice V2)
- **License Status:** CC-BY-4.0.
- **Monetization:** Fully permitted for monetized YouTube channels.
- **Recommended Video Description Attribution:**
  ```
  Narration generated with Local Voice Studio using authorized voice cloning. Voice tone technology powered by OpenVoice (CC-BY 4.0).
  ```

### 3. Policy on Non-Commercial Models (XTTS-v2 & F5-TTS)
- Models with strict non-commercial licenses (e.g., Coqui CPML) are **NOT enabled by default** in Local Voice Studio to protect YouTube creators from copyright strikes or license infringement.

---

## Ethical Voice Cloning Policy

Local Voice Studio requires users to only clone authorized human voices (their own voice or voices with explicit written consent). Voice profiles and reference recordings remain 100% on the user's local disk and are never uploaded to any remote server.
