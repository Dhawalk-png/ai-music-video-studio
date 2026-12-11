"""HTTP client for either the Stand-In Pod API or a RunPod Serverless endpoint."""
import logging
from typing import Any
from urllib.parse import quote

import httpx

from backend.config import Settings, get_settings

logger = logging.getLogger(__name__)


class RunPodConfigurationError(RuntimeError):
    """Raised when RunPod credentials or the selected endpoint are not configured."""


class RunPodRequestError(RuntimeError):
    """Raised when RunPod rejects a request or cannot be reached."""


class RunPodClient:
    def __init__(self, settings: Settings | None = None, client: httpx.Client | None = None):
        self.settings = settings or get_settings()
        self._client = client

    def _endpoint(self, endpoint_id: str | None) -> str:
        if self.settings.runpod_pod_url:
            if not self.settings.runpod_pod_api_token:
                raise RunPodConfigurationError("Pod API token is not configured. Set RUNPOD_POD_API_TOKEN in .env.")
            return self.settings.runpod_pod_url.rstrip("/")
        if not self.settings.runpod_api_key:
            raise RunPodConfigurationError("RunPod API key is not configured. Set RUNPOD_API_KEY in .env.")
        if not endpoint_id:
            raise RunPodConfigurationError("RunPod endpoint is not configured. Set the selected model's endpoint ID in .env.")
        return f"{self.settings.runpod_api_base_url.rstrip('/')}/{quote(endpoint_id, safe='')}"

    def _request(self, method: str, url: str, **kwargs: Any) -> dict[str, Any]:
        credential = self.settings.runpod_pod_api_token if self.settings.runpod_pod_url else self.settings.runpod_api_key
        headers = {"Authorization": f"Bearer {credential}", "Content-Type": "application/json"}
        try:
            if self._client:
                response = self._client.request(method, url, headers=headers, **kwargs)
            else:
                with httpx.Client(timeout=self.settings.request_timeout_seconds) as client:
                    response = client.request(method, url, headers=headers, **kwargs)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            logger.warning("RunPod request failed with HTTP %s", exc.response.status_code)
            raise RunPodRequestError(f"RunPod returned HTTP {exc.response.status_code}.") from exc
        except (httpx.RequestError, ValueError) as exc:
            logger.exception("RunPod request could not be completed")
            raise RunPodRequestError("Could not complete the RunPod request. Check the connection and endpoint configuration.") from exc

    def submit_job(self, endpoint_id: str | None, model_input: dict[str, Any]) -> dict[str, Any]:
        """Submit an asynchronous job. `model_input` is passed through unchanged."""
        base = self._endpoint(endpoint_id)
        return self._request("POST", f"{base}/run", json={"input": model_input})

    def check_job_status(self, endpoint_id: str | None, job_id: str) -> dict[str, Any]:
        """Retrieve current status for an asynchronous job."""
        base = self._endpoint(endpoint_id)
        return self._request("GET", f"{base}/status/{quote(job_id, safe='')}")

    def get_job_result(self, endpoint_id: str | None, job_id: str) -> dict[str, Any]:
        """Retrieve the result for a completed asynchronous job."""
        base = self._endpoint(endpoint_id)
        return self._request("GET", f"{base}/status/{quote(job_id, safe='')}/result")
