"""Frontend API calls."""
import httpx

from backend.config import get_settings


def _base_url() -> str:
    settings = get_settings()
    return f"http://{settings.api_host}:{settings.api_port}"


def list_projects() -> list[dict]:
    response = httpx.get(f"{_base_url()}/api/projects", timeout=5)
    response.raise_for_status()
    return response.json()


def create_project(name: str, description: str | None) -> dict:
    response = httpx.post(f"{_base_url()}/api/projects", json={"name": name, "description": description}, timeout=5)
    response.raise_for_status()
    return response.json()


def submit_generation(project_id: int, prompt: str, negative_prompt: str, steps: int, seed: int, image_name: str, image_bytes: bytes, image_type: str) -> dict:
    response = httpx.post(
        f"{_base_url()}/api/projects/{project_id}/generation/jobs",
        data={"prompt": prompt, "negative_prompt": negative_prompt, "steps": steps, "seed": seed},
        files={"reference_image": (image_name, image_bytes, image_type)},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def get_generation_job(job_id: int) -> dict:
    response = httpx.get(f"{_base_url()}/api/generation/jobs/{job_id}", timeout=60)
    response.raise_for_status()
    return response.json()


def retrieve_generation_result(job_id: int) -> tuple[dict, bytes]:
    result = httpx.post(f"{_base_url()}/api/generation/jobs/{job_id}/result", timeout=120)
    result.raise_for_status()
    clip = result.json()
    video = httpx.get(f"{_base_url()}/api/generation/clips/{clip['id']}/video", timeout=120)
    video.raise_for_status()
    return clip, video.content
