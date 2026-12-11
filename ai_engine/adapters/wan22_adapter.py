"""Wan 2.2 adapter placeholder. No endpoint schema is assumed."""
from typing import Any

from ai_engine.base_video_model import BaseVideoModel
from backend.config import get_settings
from backend.services.runpod_client import RunPodClient


class Wan22Adapter(BaseVideoModel):
    model_name = "wan22"

    def __init__(self, client: RunPodClient | None = None):
        self.client = client or RunPodClient()

    def submit(self, model_input: dict[str, Any]) -> dict[str, Any]:
        # TODO: Validate and map inputs against the deployed Wan 2.2 worker contract.
        return self.client.submit_job(get_settings().runpod_wan22_endpoint_id, model_input)

    def get_status(self, job_id: str) -> dict[str, Any]:
        return self.client.check_job_status(get_settings().runpod_wan22_endpoint_id, job_id)

    def get_result(self, job_id: str) -> dict[str, Any]:
        return self.client.get_job_result(get_settings().runpod_wan22_endpoint_id, job_id)
