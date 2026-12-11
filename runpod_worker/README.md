# Wan 2.2 + Stand-In on RunPod

The selected deployment is a **Pod** running the official [WeChatCV/Stand-In](https://github.com/WeChatCV/Stand-In) Wan 2.2 inference path. It uses Wan 2.2 T2V-A14B, matching high/low Stand-In checkpoints, and AntelopeV2 face preprocessing.

The Pod API is a small authenticated HTTP wrapper around the same shared inference function used by the optional Serverless handler. It implements RunPod-style `/run` and `/status/{job_id}` routes so the existing local app can submit, poll, and retrieve jobs using the Pod URL and a separate bearer token.

## Pod setup

Use a Pod with an A100 PCIe with 80 GB VRAM, persistent storage mounted at `/workspace`, and HTTP port `8000` exposed. Follow the step-by-step setup in the root README. `setup_pod.sh` installs the pinned Stand-In revision and dependencies in `/workspace/standin-venv`, preserving the template's base Python environment. It also creates a random API token at `/workspace/.studio_pod_api_token` with owner-only file permissions.

The model files download on the first generation to `/workspace/standin-checkpoints`. Keep enough persistent storage for the Wan 2.2 models, Stand-In weights, and AntelopeV2 files. The first job can take much longer than later jobs because it downloads weights.

## Pod API contract

The application calls the Pod HTTP service at the configured `RUNPOD_POD_URL` and authenticates with `RUNPOD_POD_API_TOKEN`. For direct requests, the service accepts the same JSON body as the Serverless worker:

```json
{
  "input": {
    "prompt": "A cinematic medium shot of the character walking through a rainy neon street.",
    "image_base64": "<base64 image bytes or data URL>",
    "negative_prompt": "blurry, low quality, distorted face",
    "seed": 123,
    "steps": 20,
    "fps": 16,
    "tiled": false
  }
}
```

The service returns a job ID from `POST /run`, reports `IN_QUEUE`, `IN_PROGRESS`, `COMPLETED`, or `FAILED` from `GET /status/{job_id}`, and returns the MP4 base64 in `GET /status/{job_id}/result`. Reference images are limited to 5 MB and inline MP4 output to 8 MB. Larger media will need object storage.

## Optional Serverless worker

`Dockerfile` and `handler.py` remain available for users who later want to build a custom RunPod Serverless endpoint. The public Wan model tiles shown in the RunPod catalog do not include Stand-In; this worker is a separate custom deployment.

## Current validation status

The code and setup instructions are prepared but have not been exercised on a live RunPod GPU. The first Pod generation must validate GPU memory, dependency compatibility, model download, HTTP proxy connectivity, and result retrieval before relying on the full workflow.
