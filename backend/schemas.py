"""Pydantic request and response schemas."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime


class GenerationJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    provider_job_id: str | None
    model_name: str
    status: str
    error_message: str | None
    created_at: datetime


class GeneratedClipRead(BaseModel):
    id: int
    generation_job_id: int | None
    file_path: str | None
    duration_seconds: float | None
    created_at: datetime
    video_url: str
