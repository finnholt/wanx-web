import asyncio
import logging
import mimetypes
import secrets
import time
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sse_starlette.sse import EventSourceResponse

from . import config, db, dashscope_client, events, oss_client

log = logging.getLogger("routes")
router = APIRouter()

ALLOWED_VIDEO_SUFFIX = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
ALLOWED_IMAGE_SUFFIX = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


async def _upload_to_oss(
    upload: UploadFile, allowed: set[str], task_id: str, role: str
) -> tuple[str, str]:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"unsupported {role} extension: {suffix or '<none>'}",
        )
    key = oss_client.build_object_key(task_id, role, suffix)
    content_type = upload.content_type or mimetypes.guess_type(f"x{suffix}")[0]
    await oss_client.put(key, upload.file, content_type)
    return key, oss_client.build_public_url(key)


@router.post("/api/tasks")
async def create_task(
    video: UploadFile = File(...),
    image: UploadFile = File(...),
    prompt: str = Form(config.DEFAULT_PROMPT),
    negative_prompt: str = Form(config.DEFAULT_NEGATIVE_PROMPT),
    resolution: str = Form("720P"),
    seed: Optional[int] = Form(None),
):
    if not config.DASHSCOPE_API_KEY:
        raise HTTPException(500, "DASHSCOPE_API_KEY not configured")
    if not config.OSS_BUCKET:
        raise HTTPException(500, "OSS_* not configured")

    task_id = secrets.token_hex(8)
    try:
        video_key, video_url = await _upload_to_oss(
            video, ALLOWED_VIDEO_SUFFIX, task_id, "video"
        )
        image_key, image_url = await _upload_to_oss(
            image, ALLOWED_IMAGE_SUFFIX, task_id, "image"
        )
    except HTTPException:
        raise
    except Exception as e:
        log.exception("oss upload failed for %s", task_id)
        raise HTTPException(502, f"OSS upload failed: {e}")

    now = time.time()
    await db.create_task(
        {
            "id": task_id,
            "status": "PENDING",
            "video_filename": video_key,
            "image_filename": image_key,
            "video_url": video_url,
            "image_url": image_url,
            "result_video_url": None,
            "dashscope_task_id": None,
            "prompt": prompt,
            "negative_prompt": negative_prompt,
            "resolution": resolution,
            "seed": seed,
            "error": None,
            "created_at": now,
            "updated_at": now,
        }
    )
    events.publish({"type": "task.created", "id": task_id})

    try:
        submitted = await dashscope_client.submit(
            video_url=video_url,
            image_url=image_url,
            prompt=prompt,
            negative_prompt=negative_prompt,
            resolution=resolution,
            seed=seed,
        )
    except Exception as e:
        log.exception("submit failed for %s", task_id)
        await db.update_task(task_id, status="FAILED", error=str(e))
        events.publish({"type": "task.updated", "id": task_id})
        raise HTTPException(502, f"submit to DashScope failed: {e}")

    await db.update_task(
        task_id,
        dashscope_task_id=submitted["task_id"],
        status="RUNNING",
    )
    events.publish({"type": "task.updated", "id": task_id})

    task = await db.get_task(task_id)
    return JSONResponse(task)


@router.get("/api/tasks")
async def get_tasks():
    return await db.list_tasks()


@router.get("/api/tasks/stream")
async def stream_tasks():
    queue = events.subscribe()

    async def gen():
        try:
            yield {"event": "hello", "data": "{}"}
            async for payload in events.stream(queue):
                yield {"event": "task", "data": payload}
        except asyncio.CancelledError:
            raise

    return EventSourceResponse(gen())


@router.get("/api/tasks/{task_id}")
async def get_task(task_id: str):
    t = await db.get_task(task_id)
    if not t:
        raise HTTPException(404, "task not found")
    return t


@router.get("/api/tasks/{task_id}/download")
async def download_result(task_id: str):
    t = await db.get_task(task_id)
    if not t:
        raise HTTPException(404, "task not found")
    name = t.get("result_video_filename")
    if not name:
        raise HTTPException(404, "result not ready")
    path = config.OUTPUTS_DIR / name
    if not path.exists():
        raise HTTPException(410, "result file missing")
    return FileResponse(
        path,
        media_type="video/mp4",
        filename=f"wanx_{task_id}{path.suffix}",
    )


@router.delete("/api/tasks/{task_id}")
async def delete_task(task_id: str):
    t = await db.get_task(task_id)
    if not t:
        raise HTTPException(404, "task not found")

    if t.get("status") in ("PENDING", "RUNNING") and t.get("dashscope_task_id"):
        try:
            await dashscope_client.cancel(t["dashscope_task_id"])
        except Exception:
            log.warning("dashscope cancel failed for %s", task_id, exc_info=True)

    for key in (t.get("video_filename"), t.get("image_filename")):
        if key:
            try:
                await oss_client.delete(key)
            except Exception:
                log.warning("oss delete failed for %s", key, exc_info=True)

    if t.get("result_video_filename"):
        p = config.OUTPUTS_DIR / t["result_video_filename"]
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass

    await db.delete_task(task_id)
    events.publish({"type": "task.deleted", "id": task_id})
    return {"ok": True}
