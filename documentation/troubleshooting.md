# Local Voice Studio - Troubleshooting Guide

## Quick Diagnostics

Before troubleshooting specific issues, run **`diagnostics.bat`** (or `scripts\diagnostics.bat`). It will verify CPU capabilities, RAM availability, FFmpeg health, and AI model checkpoints.

---

## Common Issues and Solutions

### 1. Port 8000 is Already in Use
- **Symptom:** Starting `start.bat` shows `[Errno 10048] error while attempting to bind on address ('127.0.0.1', 8000)`.
- **Solution:** Run **`stop.bat`** to terminate any lingering background backend process, or change the port by setting environment variable `set LVS_PORT=8001` before running `start.bat`.

---

### 2. Audio Quality Analysis Reports Low Score or Clipping
- **Symptom:** Voice profile creation shows a warning `Quality Score: 45/100 - Detected 120 clipped peaks`.
- **Cause:** Microphone gain is set too high or speech was recorded too close to the microphone.
- **Solution:**
  - Lower microphone input volume in Windows Sound Settings to ~75%.
  - Keep your mouth about 6 inches (15 cm) away from the microphone and use a pop filter.
  - Record in a quiet room with minimal room echo / reverb.
  - Speak naturally for at least 15 to 30 seconds.

---

### 3. Generation Takes Longer on Older CPUs
- **Symptom:** Paragraph generation takes 15–20 seconds.
- **Explanation:** Local Voice Studio performs genuine deep learning neural inference on your CPU. Speech generation speed depends on your CPU's single-core and multi-core performance:
  - Kokoro base generation typically runs at ~0.5x RTF (5s of speech in ~2.5s).
  - OpenVoice Tone Color Transfer typically takes ~1.5x RTF on modern CPUs (5s of speech in ~7.5s).
- **Optimization:**
  - Ensure other CPU-heavy programs (games, 3D rendering) are closed during batch generation.
  - In `Settings`, verify that your operating mode matches your RAM size.

---

### 4. Background Job Paused or Interrupted
- **Symptom:** You were generating a 50-paragraph documentary and restarted the computer.
- **Solution:**
  - Local Voice Studio immediately persists every completed segment to SQLite.
  - When you reopen the project in **Documentary Studio**, all completed paragraphs are already saved with their green checkmarks.
  - Simply click **Generate All** to continue from the first unfinished segment.

---

### 5. Exported Audio Sounds Quiet on YouTube
- **Solution:** In the **Audio Studio**, use the **YouTube Broadcast Preset** which automatically applies the **-14 LUFS** loudness normalization filter via local FFmpeg. This prevents YouTube from penalizing or drastically volume-limiting your video.
