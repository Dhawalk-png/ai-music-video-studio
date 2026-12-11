# AI Music Video Studio

A modular local application for organizing music video projects and submitting video-generation jobs to a RunPod GPU. The current Stand-In route uses a RunPod **Pod** running Wan 2.2 A14B + Stand-In; no RunPod API key or Serverless endpoint ID is needed for this route.

## Local application setup (Windows / PowerShell)

From the project folder:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Start the API and Streamlit UI in separate terminals:

```powershell
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
python -m streamlit run frontend/app.py
```

## Run Stand-In on a RunPod Pod

The Pod is a general GPU machine; the setup script installs the pinned official Stand-In implementation and its Wan 2.2 dependencies. Use an **A100 PCIe with 80 GB VRAM** for this A14B inference path. The official dependency file pins PyTorch 2.7.0, so setup installs the inference environment in a separate virtual environment instead of replacing the Pod's base Python packages.

1. Create a RunPod Pod with the PyTorch template, an 80 GB A100 PCIe, at least 100 GB persistent volume storage mounted at `/workspace`, and expose port `8000` as HTTP.
2. Open the Pod's Web Terminal or JupyterLab terminal and run:

   ```bash
   git clone https://github.com/Dhawalk-png/ai-music-video-studio.git /workspace/ai-music-video-studio
   cd /workspace/ai-music-video-studio
   bash runpod_worker/setup_pod.sh
   bash runpod_worker/start_pod_api.sh --background
   ```

3. Check the service at `https://<POD_ID>-8000.proxy.runpod.net/health`.
4. In the Pod terminal, display the generated local API token with `cat /workspace/.studio_pod_api_token`. Copy it into the local project's `.env` file along with the Pod URL:

   ```dotenv
   RUNPOD_POD_URL=https://<POD_ID>-8000.proxy.runpod.net
   RUNPOD_POD_API_TOKEN=<paste-token-here>
   ```

   Keep the token private and keep `.env` out of Git. The token is generated on the Pod and is not your RunPod account API key.

The first generation downloads the Wan 2.2, Stand-In, and AntelopeV2 weights into `/workspace/standin-checkpoints`; allow a long first-run timeout and keep the Pod's volume. Pod job state and base64 results live in memory until the app retrieves them, so avoid restarting the Pod during a generation.

## Cost and lifecycle

Pods bill while the GPU Pod is running, including idle time. Stop the Pod when you are not generating; the persistent volume can continue to incur storage charges. Check the current RunPod dashboard for the selected GPU and storage rates.

## Project layout

```text
frontend/       Streamlit interface and API client
backend/        FastAPI API, routes, services, and SQLite persistence
ai_engine/      Video-model interface and adapters
runpod_worker/  Shared Stand-In inference, Pod API, Pod setup, optional Serverless handler
editor/         Future timeline and export services
media/          Local database and generated media (ignored by Git)
```

The Pod path has not yet been exercised on a live RunPod GPU. The first cloud generation is a required smoke test for dependency compatibility, model downloads, GPU memory, proxy access, and output retrieval.
