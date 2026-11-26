# Local Voice Studio - User Guide

## Core Production Workflow

Local Voice Studio enables YouTube documentary creators to produce professional narration in five primary steps:

```
Create Voice Profile ──► Write Script ──► Generate Speech ──► Edit Audio ──► Export
```

---

## 1. Creating a Cloned Voice Profile

1. Click **Create Voice** in the left sidebar.
2. Enter your voice name (e.g. `My YouTube Documentary Voice`), language, and tags.
3. Record or import audio:
   - **Microphone:** Click *Start Recording* and speak 15 to 30 seconds of clean narration. Click *Stop & Analyze*.
   - **Upload:** Upload an existing WAV, MP3, FLAC, or M4A voice sample.
4. Review the **Audio Quality Analysis**:
   - Inspect the quality score (0–100), clipping detection, RMS volume, and silence ratio.
   - Review automated recommendations for cleaner recordings.
5. Click **Create AI Voice Profile**:
   - OpenVoice V2 extracts your unique vocal timbre and speaker embedding locally.
   - A verification test sample is synthesized and played back.
6. The cloned profile is saved to your local database and is reusable across all future projects.

---

## 2. Professional Text-to-Speech Workspace

1. Navigate to **Text to Speech**.
2. Select your voice from **My Cloned Voices** or choose from 54 **Studio Narrators**.
3. Configure narration pace:
   - *Speaking Pace:* 0.6x to 1.6x.
   - *Voice Similarity (Tone Strength):* 0.1 to 0.8 (controls reference timbre transfer).
   - *Narration Style:* Documentary, Conversational, Calm Story, Dramatic.
4. Click **Generate Speech**.
5. Listen to the generated audio in the integrated player or click **Download WAV**.

---

## 3. Documentary Studio (Long-Form Narration)

The **Documentary Studio** is designed specifically for long YouTube scripts (5 min, 10 min, 20 min, 30 min, 60 min):

1. Click **Documentary Studio**.
2. Enter your project title and paste your complete script.
3. Organize into chapters using headings:
   ```markdown
   # Chapter 1: The Discovery
   In 1922, excavation teams entered the Valley of the Kings...

   # Chapter 2: The Chamber of Gold
   Beneath the desert floor lay a sealed subterranean vault...
   ```
4. Click **Auto-Segment Script**:
   - The studio automatically splits the script into ordered chapters and paragraph segments.
   - Each segment displays word count, estimated duration, and pause settings.
5. Generating Audio:
   - **Generate Individual Paragraph:** Click the *Generate* button next to any paragraph to generate it on CPU.
   - **Instant Paragraph Regeneration:** If you don't like a specific line, click *Regenerate* on that exact segment without having to re-synthesize the rest of the documentary!
   - **Generate All:** Queues all pending paragraphs with a real-time progress bar.
6. **Assemble Master Narration:**
   - Click *Assemble Master*.
   - Local Voice Studio stitches all completed paragraphs together, inserting exact documentary silence pauses (0.5s between paragraphs, 2.0s between chapters).
   - Click *Download Master WAV*.

---

## 4. Audio Studio & Multi-Track Mixing

1. Navigate to **Audio Studio**.
2. View the interactive waveform of your assembled narration.
3. Balance multi-track channels:
   - Voice Narration Track (0% – 150%)
   - Background Music (BGM) Track (0% – 100%)
   - Sound Effects (SFX) Track (0% – 100%)
4. Export with YouTube Broadcast Standards:
   - Format: WAV (24-bit PCM), MP3 (320kbps), FLAC, or OGG.
   - Sample Rate: 48,000 Hz broadcast standard.
   - Loudness Target: **-14 LUFS** (YouTube & Spotify standard) via FFmpeg EBU R128 loudnorm filter.

---

## 5. Offline Speech-to-Text & Subtitles

1. Navigate to **Transcribe & Subs**.
2. Upload any video audio track or recording.
3. Whisper transcribes speech on CPU and generates:
   - Complete plaintext script.
   - Synchronized **.SRT** subtitle file.
   - Web **.VTT** subtitle file.
