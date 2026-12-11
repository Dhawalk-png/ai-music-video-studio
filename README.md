# AI Music Video Studio

A modular local application for organizing music video projects and orchestrating future remote video generation. The laptop runs the Streamlit interface and FastAPI backend; GPU inference is intended to run on separately configured RunPod Serverless endpoints.

Phase 1 includes project management, SQLite persistence, API health and project endpoints, a RunPod Serverless client, and model adapter interfaces. It does not generate video yet.

## Requirements

- Windows 10/11
- Python 3.10 or newer
- FFmpeg installed and available on `PATH` for later media processing (not needed to launch Phase 1)
- RunPod credentials and endpoint IDs are optional until remote generation is configured

## Setup (PowerShell)

From the project directory, activate the existing virtual environment and install the application dependencies:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` when you have real RunPod credentials and endpoint IDs. Do not commit `.env`.

## Start the application

Open two PowerShell terminals in the project directory. Activate the environment in each.

Terminal 1 — API:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2 — Streamlit:

```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run frontend/app.py
```

Open the URL printed by Streamlit (usually `http://localhost:8501`). The API health endpoint is `http://127.0.0.1:8000/health`; interactive API documentation is at `http://127.0.0.1:8000/docs`.

The SQLite database is created at `media/studio.db` on first API startup. The app can start without RunPod configuration. Attempting to submit/check a remote job without the required key or endpoint produces a clear configuration error.

## Project layout

```text
frontend/       Streamlit app and reusable UI components
backend/        FastAPI app, API routes, services, and SQLAlchemy database
ai_engine/      Shared video-model interface and Wan 2.2 adapter
runpod_worker/  Wan 2.2 + Stand-In Serverless worker
editor/         Future timeline and export services
media/          Local project database and user media (ignored by Git)
```

## Current generation status

The Wan 2.2 adapter remains a placeholder until a custom RunPod endpoint is deployed. `runpod_worker/` wraps the official Stand-In Wan 2.2 inference path. Its first cloud run must validate GPU memory, cold-start download time, and inference compatibility before the Streamlit UI is connected.
