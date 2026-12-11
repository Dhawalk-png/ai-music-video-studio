"""RunPod-backed generation job endpoints for Wan 2.2 + Stand-In."""
import base64
import binascii
import logging
import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.config import ROOT_DIR, get_settings
from backend.database.db import get_db
from backend.database.models import GeneratedClip, GenerationJob, Project
from backend.schemas import GeneratedClipRead, GenerationJobRead
from backend.services.runpod_client import (
    RunPodClient,
    RunPodConfigurationError,
    RunPodRequestError,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["video generation"])
MAX_REFERENCE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
JOB_STATUSES = {"IN_QUEUE": "queued", "IN_PROGRESS": "running", "COMPLETED": "completed", "FAILED": "failed", "CANCELLED": "cancelled", "TIMED_OUT": "failed"}


def _client() -> tuple[RunPodClient, str]:
    settings = get_settings()
    client = RunPodClient(settings)
    if settings.runpod_pod_url:
        if not settings.runpod_pod_api_token:
            raise HTTPException(status_code=503, detail="Set RUNPOD_POD_API_TOKEN in .env to connect to the Pod API.")
        return client, "pod"
    if not settings.runpod_wan22_endpoint_id:
        raise HTTPException(
            status_code=503,
            detail="Stand-In is not connected. Set RUNPOD_POD_URL and RUNPOD_POD_API_TOKEN for a Pod, or configure the optional Serverless endpoint settings in .env.",
        )
    if not settings.runpod_api_key:
        raise HTTPException(status_code=503, detail="Set RUNPOD_API_KEY in .env to submit remote generation jobs.")
    return client, settings.runpod_wan22_endpoint_id


def _provider_status(value: str | None) -> str:
    return JOB_STATUSES.get((value or "").upper(), (value or "running").lower())


@router.post("/projects/{project_id}/generation/jobs", response_model=GenerationJobRead, status_code=status.HTTP_202_ACCEPTED)
async def submit_generation_job(
    project_id: int,
    prompt: str = Form(..., min_length=1, max_length=4000),
    negative_prompt: str = Form("", max_length=4000),
    steps: int = Form(20, ge=1, le=100),
    seed: int = Form(0, ge=0, le=2**31 - 1),
    reference_image: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    if reference_image.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="Upload a JPEG, PNG, or WebP reference image.")
    image_bytes = await reference_image.read(MAX_REFERENCE_BYTES + 1)
    if not image_bytes:
        raise HTTPException(status_code=400, detail="The reference image is empty.")
    if len(image_bytes) > MAX_REFERENCE_BYTES:
        raise HTTPException(status_code=413, detail="The reference image must be 5 MB or smaller.")

    client, endpoint_id = _client()
    job = GenerationJob(
        project_id=project_id,
        model_name="wan2.2-t2v-a14b+stand-in",
        status="submitting",
        request_payload={"prompt": prompt.strip(), "negative_prompt": negative_prompt.strip(), "steps": steps, "seed": seed},
    )
    db.add(job)
    try:
        db.commit()
        db.refresh(job)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Could not create generation job record")
        raise HTTPException(status_code=500, detail="Could not save the generation job.") from exc

    worker_input = {
        "prompt": prompt.strip(),
        "negative_prompt": negative_prompt.strip(),
        "image_base64": base64.b64encode(image_bytes).decode("ascii"),
        "steps": steps,
        "seed": seed,
        "fps": 16,
        "tiled": False,
    }
    try:
        response = client.submit_job(endpoint_id, worker_input)
        provider_id = response.get("id") or response.get("job_id")
        if not provider_id:
            raise RunPodRequestError("RunPod accepted no job ID in its response.")
        job.provider_job_id = str(provider_id)
        job.status = _provider_status(response.get("status", "IN_QUEUE"))
        db.commit()
        db.refresh(job)
        return job
    except (RunPodConfigurationError, RunPodRequestError) as exc:
        job.status = "failed"
        job.error_message = str(exc)
        db.commit()
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Could not save RunPod job ID")
        raise HTTPException(status_code=500, detail="RunPod job was submitted, but its ID could not be saved.") from exc


@router.get("/generation/jobs/{job_id}", response_model=GenerationJobRead)
def get_generation_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(GenerationJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Generation job not found.")
    if job.provider_job_id and job.status not in {"completed", "failed", "cancelled"}:
        client, endpoint_id = _client()
        try:
            response = client.check_job_status(endpoint_id, job.provider_job_id)
            job.status = _provider_status(response.get("status"))
            job.error_message = response.get("error") or job.error_message
            db.commit()
            db.refresh(job)
        except (RunPodConfigurationError, RunPodRequestError) as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
    return job


@router.post("/generation/jobs/{job_id}/result", response_model=GeneratedClipRead)
def save_generation_result(job_id: int, db: Session = Depends(get_db)):
    job = db.get(GenerationJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Generation job not found.")
    existing = db.scalar(select(GeneratedClip).where(GeneratedClip.generation_job_id == job_id))
    if existing:
        return GeneratedClipRead(
            id=existing.id,
            generation_job_id=existing.generation_job_id,
            file_path=existing.file_path,
            duration_seconds=existing.duration_seconds,
            created_at=existing.created_at,
            video_url=f"/api/generation/clips/{existing.id}/video",
        )
    if job.status != "completed" or not job.provider_job_id:
        raise HTTPException(status_code=409, detail="The generation job is not complete yet.")

    client, endpoint_id = _client()
    try:
        response = client.get_job_result(endpoint_id, job.provider_job_id)
    except (RunPodConfigurationError, RunPodRequestError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    output = response.get("output") or {}
    encoded = output.get("video_base64") if isinstance(output, dict) else None
    if not isinstance(encoded, str) or not encoded:
        raise HTTPException(status_code=502, detail="RunPod completed the job but did not return an MP4 result.")
    try:
        video_bytes = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(status_code=502, detail="RunPod returned invalid base64 video data.") from exc

    media_dir = ROOT_DIR / "media" / "generated_clips"
    media_dir.mkdir(parents=True, exist_ok=True)
    output_path = media_dir / f"generation_{job.id}.mp4"
    output_path.write_bytes(video_bytes)
    clip = GeneratedClip(project_id=job.project_id, generation_job_id=job.id, file_path=str(output_path))
    try:
        db.add(clip)
        db.commit()
        db.refresh(clip)
    except SQLAlchemyError as exc:
        db.rollback()
        output_path.unlink(missing_ok=True)
        logger.exception("Could not save generated clip record")
        raise HTTPException(status_code=500, detail="The clip downloaded, but its record could not be saved.") from exc
    return GeneratedClipRead(
        id=clip.id,
        generation_job_id=clip.generation_job_id,
        file_path=clip.file_path,
        duration_seconds=clip.duration_seconds,
        created_at=clip.created_at,
        video_url=f"/api/generation/clips/{clip.id}/video",
    )


@router.get("/generation/clips/{clip_id}/video")
def get_generated_video(clip_id: int, db: Session = Depends(get_db)):
    clip = db.get(GeneratedClip, clip_id)
    if clip is None or not clip.file_path:
        raise HTTPException(status_code=404, detail="Generated clip not found.")
    path = Path(clip.file_path)
    try:
        path.resolve().relative_to((ROOT_DIR / "media" / "generated_clips").resolve())
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Generated clip file is unavailable.") from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Generated clip file is unavailable.")
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", path.name)
    return FileResponse(path, media_type="video/mp4", filename=safe_name)
