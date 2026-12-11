"""Shared Wan 2.2 + Stand-In inference logic and Serverless entry point."""
from __future__ import annotations

import base64
import binascii
import logging
import os
import subprocess
import sys
import threading
import uuid
from pathlib import Path
from typing import Any

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s [standin-worker] %(message)s",
)
logger = logging.getLogger("standin-worker")

STAND_IN_DIR = Path(os.getenv("STAND_IN_DIR", "/opt/Stand-In"))
MODEL_CACHE_DIR = Path(os.getenv("MODEL_CACHE_DIR", "/runpod-volume/checkpoints"))
INPUT_DIR = Path(os.getenv("WORKER_INPUT_DIR", "/tmp/standin-input"))
OUTPUT_DIR = Path(os.getenv("WORKER_OUTPUT_DIR", "/tmp/standin-output"))
# Keep base64 requests and responses below RunPod Serverless payload limits.
# Larger media should move through object storage instead of inline JSON.
MAX_REFERENCE_IMAGE_BYTES = int(os.getenv("MAX_REFERENCE_IMAGE_MB", "5")) * 1024 * 1024
MAX_INLINE_VIDEO_BYTES = int(os.getenv("MAX_INLINE_VIDEO_MB", "8")) * 1024 * 1024
_model_lock = threading.Lock()
_models_ready = False


class WorkerInputError(ValueError):
    """The submitted request is missing or contains invalid fields."""


def _required_string(data: dict[str, Any], name: str, max_length: int) -> str:
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        raise WorkerInputError(f"'{name}' must be a non-empty string.")
    value = value.strip()
    if len(value) > max_length:
        raise WorkerInputError(f"'{name}' must be at most {max_length} characters.")
    return value


def _decode_reference_image(data: dict[str, Any], destination: Path) -> None:
    encoded = data.get("image_base64")
    if not isinstance(encoded, str) or not encoded.strip():
        raise WorkerInputError("Provide the character reference as 'image_base64'.")
    encoded = encoded.strip()
    if encoded.startswith("data:"):
        header, separator, encoded = encoded.partition(",")
        if not separator or ";base64" not in header:
            raise WorkerInputError("'image_base64' data URL must use base64 encoding.")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise WorkerInputError("'image_base64' is not valid base64 data.") from exc
    if not raw:
        raise WorkerInputError("The reference image is empty.")
    if len(raw) > MAX_REFERENCE_IMAGE_BYTES:
        limit_mb = MAX_REFERENCE_IMAGE_BYTES // (1024 * 1024)
        raise WorkerInputError(f"The reference image exceeds the {limit_mb} MB limit.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(raw)


def _ensure_models() -> None:
    """Download the official Wan 2.2, Stand-In, and face-preprocessor files once per worker."""
    global _models_ready
    if _models_ready:
        return
    with _model_lock:
        if _models_ready:
            return

        if not (STAND_IN_DIR / "download_models.py").is_file():
            raise RuntimeError(f"Stand-In source was not found at {STAND_IN_DIR}.")
        MODEL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        checkpoints_link = STAND_IN_DIR / "checkpoints"
        if checkpoints_link.is_symlink():
            if checkpoints_link.resolve() != MODEL_CACHE_DIR.resolve():
                checkpoints_link.unlink()
                checkpoints_link.symlink_to(MODEL_CACHE_DIR, target_is_directory=True)
        elif checkpoints_link.exists():
            if checkpoints_link.resolve() != MODEL_CACHE_DIR.resolve():
                raise RuntimeError(
                    f"Unexpected checkpoint directory at {checkpoints_link}; "
                    "set MODEL_CACHE_DIR to that path or remove it from the image."
                )
        else:
            checkpoints_link.symlink_to(MODEL_CACHE_DIR, target_is_directory=True)

        marker = MODEL_CACHE_DIR / ".wan22_standin_download_complete"
        required_files = [
            MODEL_CACHE_DIR / "Stand-In" / "Stand-In_wan2.2_T2V_A14B_high.ckpt",
            MODEL_CACHE_DIR / "Stand-In" / "Stand-In_wan2.2_T2V_A14B_low.ckpt",
            MODEL_CACHE_DIR / "Wan2.2" / "t2v" / "high_noise_model" / "diffusion_pytorch_model-00001-of-00006.safetensors",
            MODEL_CACHE_DIR / "Wan2.2" / "t2v" / "low_noise_model" / "diffusion_pytorch_model-00001-of-00006.safetensors",
            MODEL_CACHE_DIR / "antelopev2" / "models" / "antelopev2" / "1k3d68.onnx",
        ]
        files_present = all(path.is_file() for path in required_files)
        if not marker.exists() or not files_present:
            logger.info("Downloading Wan 2.2, Stand-In, and AntelopeV2 checkpoints; first startup can take a while")
            subprocess.run(
                [sys.executable, "download_models.py", "--wan_version", "2.2"],
                cwd=STAND_IN_DIR,
                check=True,
            )
            missing = [str(path) for path in required_files if not path.is_file()]
            if missing:
                raise RuntimeError("Model download finished, but required files are missing: " + ", ".join(missing))
            marker.write_text("ok\n", encoding="utf-8")
        _models_ready = True


def _number(data: dict[str, Any], name: str, default: int, minimum: int, maximum: int) -> int:
    value = data.get(name, default)
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise WorkerInputError(f"'{name}' must be an integer between {minimum} and {maximum}.")
    return value


def generate(payload: dict[str, Any]) -> dict[str, Any]:
    """Generate an identity-conditioned Wan 2.2 clip and return it as base64 MP4."""
    if not isinstance(payload, dict):
        raise WorkerInputError("Request input must be a JSON object.")

    prompt = _required_string(payload, "prompt", 4000)
    negative_prompt = payload.get("negative_prompt", "")
    if not isinstance(negative_prompt, str) or len(negative_prompt) > 4000:
        raise WorkerInputError("'negative_prompt' must be text no longer than 4000 characters.")
    seed = _number(payload, "seed", 0, 0, 2**31 - 1)
    steps = _number(payload, "steps", 20, 1, 100)
    fps = _number(payload, "fps", 16, 1, 60)
    quality = _number(payload, "quality", 8, 1, 9)
    tiled = payload.get("tiled", False)
    if not isinstance(tiled, bool):
        raise WorkerInputError("'tiled' must be true or false.")

    request_id = uuid.uuid4().hex
    image_path = INPUT_DIR / f"{request_id}.png"
    output_path = OUTPUT_DIR / f"{request_id}.mp4"
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    _decode_reference_image(payload, image_path)

    try:
        _ensure_models()
        command = [
            sys.executable,
            "infer.py",
            "--ip_image", str(image_path),
            "--prompt", prompt,
            "--output", str(output_path),
            "--seed", str(seed),
            "--num_inference_steps", str(steps),
            "--wan_version", "2.2",
            "--base_path", str(MODEL_CACHE_DIR / "Wan2.2" / "t2v"),
            "--stand_in_path", str(MODEL_CACHE_DIR / "Stand-In"),
            "--antelopv2_path", str(MODEL_CACHE_DIR / "antelopev2"),
            "--fps", str(fps),
            "--quality", str(quality),
        ]
        if negative_prompt.strip():
            command.extend(["--negative_prompt", negative_prompt.strip()])
        if tiled:
            command.append("--tiled")

        logger.info("Starting Stand-In job %s (steps=%s, fps=%s)", request_id, steps, fps)
        subprocess.run(command, cwd=STAND_IN_DIR, check=True)

        if not output_path.is_file():
            raise RuntimeError("Stand-In inference finished without creating an MP4 file.")
        video_size = output_path.stat().st_size
        if video_size > MAX_INLINE_VIDEO_BYTES:
            limit_mb = MAX_INLINE_VIDEO_BYTES // (1024 * 1024)
            raise RuntimeError(
                f"Generated MP4 is larger than the {limit_mb} MB inline-response limit. "
                "Configure object storage before returning longer or higher-quality clips."
            )
        encoded_video = base64.b64encode(output_path.read_bytes()).decode("ascii")
        return {
            "status": "completed",
            "video_mime_type": "video/mp4",
            "video_base64": encoded_video,
            "filename": f"standin_{request_id}.mp4",
            "model": "wan2.2-t2v-a14b+stand-in",
            "fps": fps,
            "seed": seed,
        }
    except subprocess.CalledProcessError as exc:
        logger.exception("Stand-In inference process failed for job %s", request_id)
        raise RuntimeError(f"Stand-In inference failed (process exit code {exc.returncode}). Check worker logs.") from exc
    finally:
        image_path.unlink(missing_ok=True)
        output_path.unlink(missing_ok=True)


def handler(event: dict[str, Any]) -> dict[str, Any]:
    """RunPod Serverless adapter around the shared generation function."""
    payload = event.get("input", event)
    if not isinstance(payload, dict):
        raise WorkerInputError("Request input must be a JSON object.")
    return generate(payload)


if __name__ == "__main__":
    import runpod

    runpod.serverless.start({"handler": handler})
