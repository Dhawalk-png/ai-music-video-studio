# Wan 2.2 + Stand-In RunPod worker

This is a custom Serverless worker wrapper around the official [WeChatCV/Stand-In](https://github.com/WeChatCV/Stand-In) Wan 2.2 inference script. It is separate from the laptop application and does not install GPU models locally.

## What it runs

- Wan 2.2 T2V-A14B as the video backbone.
- The matching high/low Stand-In checkpoints for identity conditioning.
- AntelopeV2 face preprocessing required by Stand-In.

The worker downloads public model files on its first job into `MODEL_CACHE_DIR` (default `/runpod-volume/checkpoints`). Attach a persistent RunPod network volume at `/runpod-volume` so model files survive worker restarts. The first job has a long cold start while weights download. Configure the endpoint job timeout accordingly. Wan 2.2 A14B needs a large GPU; choose the GPU based on the current model and RunPod requirements before deploying.

## Worker request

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

For the initial smoke test, send a reference image no larger than 5 MB and the response returns an MP4 as `video_base64` up to 8 MB. RunPod limits request and response payloads, so longer or higher-quality clips need object storage instead of inline JSON. The main application can switch to object storage after the first worker test.

## Build

Build from the project root, using `runpod_worker/Dockerfile` as the Dockerfile, or from this folder with the Dockerfile path adjusted. The GitHub deployment flow needs the project pushed to a repository RunPod can access. Do not include `.env` or secrets in the image.

```powershell
docker build -f runpod_worker/Dockerfile -t ai-music-video-standin-worker:dev .
```

The endpoint must mount its persistent volume at `/runpod-volume`. Set `MODEL_CACHE_DIR=/runpod-volume/checkpoints`. The worker loads the models for each job by calling the official Stand-In inference script; this is intentionally conservative and may have slower per-job startup than a future in-process pipeline.

## Status

This worker code is prepared for deployment, but it has not been built or exercised on a RunPod GPU yet. The first cloud smoke test is required to confirm GPU memory, cold-start download time, dependency compatibility, and the official Wan 2.2 inference path before connecting the Streamlit UI.
