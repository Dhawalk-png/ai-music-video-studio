"""Shared contract for remote video generation adapters."""
from abc import ABC, abstractmethod
from typing import Any


class BaseVideoModel(ABC):
    model_name: str

    @abstractmethod
    def submit(self, model_input: dict[str, Any]) -> dict[str, Any]:
        """Submit one model-specific input payload and return the provider response."""

    @abstractmethod
    def get_status(self, job_id: str) -> dict[str, Any]:
        """Return the provider's current job status."""

    @abstractmethod
    def get_result(self, job_id: str) -> dict[str, Any]:
        """Return the completed provider result."""
