from typing import Optional, Literal
from pydantic import BaseModel

TaskStatus = Literal["PENDING", "RUNNING", "SUCCEEDED", "FAILED"]


class TaskOut(BaseModel):
    id: str
    status: TaskStatus
    video_filename: str
    image_filename: str
    video_url: Optional[str] = None
    result_video_url: Optional[str] = None
    result_video_filename: Optional[str] = None
    image_url: Optional[str] = None
    dashscope_task_id: Optional[str] = None
    prompt: str
    negative_prompt: str
    resolution: str
    seed: Optional[int] = None
    error: Optional[str] = None
    created_at: float
    updated_at: float
