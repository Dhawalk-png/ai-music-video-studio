"""Small authenticated HTTP job API for running Stand-In on a RunPod Pod."""
from __future__ import annotations

import hmac
import logging
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException

from runpod_worker.handler import WorkerInputError, generate

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s [standin-pod] %(message)s",
)
logger = logging.getLogger("standin-pod")

app = FastAPI(title="AI Music Video Studio — Stand-In Pod API", version="1.0.0")
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="standin-job")
_jobs: dict[str, dict[str, Any]] = {}
_jobs_lock = threading.Lock()


def _authorize(authorization: str | None = Header(default=None)) -> None:
    expected = os.getenv("STUDIO_POD_API_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="Pod API token is not configured.")
    scheme, _, supplied = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Invalid bearer token.")


def _run_job(job_id: str, payload: dict[str, Any]) -> None:
    with _jobs_lock:
        _jobs[job_id]["status"] = "IN_PROGRESS"
    try:
        output = generate(payload)
    except WorkerInputError as exc:
        logger.info("Job %s rejected: %s", job_id, exc)
        with _jobs_lock:
            _jobs[job_id].update(status="FAILED", error=str(exc))
    except Exception as exc:  # Keep tracebacks in Pod logs; return a concise job error.
        logger.exception("Stand-In job %s failed", job_id)
        with _jobs_lock:
            _jobs[job_id].update(status="FAILED", error=f"Stand-In generation failed: {exc}")
    else:
        with _jobs_lock:
            _jobs[job_id].update(status="COMPLETED", output=output)


@app.get("/health")
def health() -> dict[str, str | bool]:
    return {"status": "ok", "token_configured": bool(os.getenv("STUDIO_POD_API_TOKEN"))}


@app.post("/run", dependencies=[Depends(_authorize)])
def submit_job(body: dict[str, Any]) -> dict[str, str]:
    payload = body.get("input", body)
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Request input must be a JSON object.")
    job_id = uuid.uuid4().hex
    with _jobs_lock:
        _jobs[job_id] = {"status": "IN_QUEUE"}
    _executor.submit(_run_job, job_id, payload)
    return {"id": job_id, "status": "IN_QUEUE"}


@app.get("/status/{job_id}", dependencies=[Depends(_authorize)])
def get_job_status(job_id: str) -> dict[str, Any]:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found. It may have expired after a Pod restart.")
        result = {"id": job_id, "status": job["status"]}
        if job.get("error"):
            result["error"] = job["error"]
        return result


@app.get("/status/{job_id}/result", dependencies=[Depends(_authorize)])
def get_job_result(job_id: str) -> dict[str, Any]:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found. It may have expired after a Pod restart.")
        if job["status"] != "COMPLETED":
            raise HTTPException(status_code=409, detail=f"Job is {job['status']}.")
        return {"id": job_id, "status": job["status"], "output": job["output"]}

