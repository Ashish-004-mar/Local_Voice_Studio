# Local Voice Studio

Local Voice Studio is a Windows-first audio workstation for running text-to-speech, authorized voice cloning, and transcription on your own computer. The interface runs in your browser, with a local FastAPI backend and SQLite database.

## What you can do

- Generate narration with built-in voices, choose a language, and replay or download earlier generations from History.
- Record or upload a voice sample, review the recording and reference transcript, and create a reusable voice profile. Use your own voice or obtain the speaker's explicit permission.
- Transcribe audio locally, with multilingual Faster Whisper and optional Hindi IndicConformer support.
- Break a documentary script into segments, generate and revise individual clips, then assemble the narration.
- Inspect waveforms, mix narration with background audio, and export audio in Audio Studio.
- Track long-running work through the background job indicator and inspect available engines in Model Manager.

## Windows quick start

You need 64-bit Windows 10 or 11, Python 3.10–3.12 and Node.js 22.12+ or 24 LTS with npm. Put Python and Node.js on PATH. The first installation and model downloads require internet access and several gigabytes of free space, depending on the models you use.

From Command Prompt:

```bat
git clone https://github.com/Ashish-004-mar/Local_Voice_Studio.git
cd Local_Voice_Studio
install.bat
start.bat
```

The installer creates the backend virtual environment, installs the CPU PyTorch build and app dependencies, provisions FFmpeg, initializes SQLite, and builds the frontend. The launcher starts the app at [localhost:8000](http://localhost:8000) and attempts to download Kokoro's model and voice files when its model file is missing. Start with a built-in voice in **Text-to-Speech** to check the installation.

Use **Model Manager** to check which engines the app detects. Voice cloning and additional language or transcription engines may require separate weights or Python packages. Once the dependencies and weights for a workflow are available locally, that workflow can run offline. Use `diagnostics.bat` to inspect your setup and `stop.bat` to stop the app.

## Engines

| Workflow | Engines in the codebase |
| --- | --- |
| Built-in text-to-speech | Kokoro, Piper Hindi, and Meta MMS for supported Indic languages |
| Voice cloning | OpenVoice V2, XTTS-v2, and IndicF5 |
| Transcription | Faster Whisper and Hindi IndicConformer |

Language and voice availability depend on the selected engine and installed weights. Review the upstream terms for the exact model and weights you use before distributing generated audio. The [model notes](documentation/model_licenses.md) describe selected dependencies.

## Project layout

| Path | Purpose |
| --- | --- |
| `backend/` | FastAPI entry point, audio and model services, SQLite persistence, and background jobs |
| `frontend/` | React and TypeScript interface, built with Vite |
| `scripts/` | Windows installation, launch, stop, update, and diagnostics scripts |
| `tests/` | Unit, regression, and acceptance tests |
| `documentation/` | Setup, operation, and architecture guides |
| `models/`, `storage/` | Local model weights and runtime data created during setup or use |

Recordings, voice profiles, exports, and the database live under `storage/`. Back up that directory to preserve your work. Keep the server bound to loopback for local use.

## Development

Start the backend on port 8000 with `start.bat`. In a second Command Prompt, start the frontend development server:

```bat
cd frontend
npm ci
npm run dev
```

Open [localhost:5173](http://localhost:5173) for the Vite development UI. The backend provides [interactive API docs](http://localhost:8000/docs) and a [health endpoint](http://localhost:8000/api/health).

Run `npm run build` or `npm run lint` from `frontend/`. From the repository root, run the backend unit tests with:

```bat
backend\venv\Scripts\python.exe -m unittest discover -s tests/unit -p "test_*.py"
```

Some integration and acceptance tests require installed models, local fixtures, or a running backend. Use a development copy for tests that write to local storage.

## Documentation

- [Installation](documentation/installation.md)
- [User guide](documentation/user_guide.md)
- [Offline usage](documentation/offline_usage.md)
- [Architecture](documentation/architecture.md)
- [Troubleshooting](documentation/troubleshooting.md)
