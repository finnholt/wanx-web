import asyncio
import logging
import time
from urllib.parse import urlparse
import httpx
from . import config, db, dashscope_client, events, oss_client

log = logging.getLogger("poller")

_DASHSCOPE_TO_LOCAL = {
    "PENDING": "PENDING",
    "RUNNING": "RUNNING",
    "SUCCEEDED": "SUCCEEDED",
    "FAILED": "FAILED",
    "CANCELED": "FAILED",
    "UNKNOWN": "FAILED",
}


async def _download_result(task_id: str, url: str) -> str:
    """Stream DashScope's signed video URL to outputs/ before the link expires.
    Returns the local filename.
    """
    suffix = ".mp4"
    path = urlparse(url).path
    if "." in path.rsplit("/", 1)[-1]:
        suffix = "." + path.rsplit(".", 1)[-1].split("?")[0]
    name = f"{task_id}{suffix}"
    dest = config.OUTPUTS_DIR / name
    tmp = dest.with_suffix(dest.suffix + ".part")
    async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, read=300.0)) as client:
        async with client.stream("GET", url) as r:
            r.raise_for_status()
            with tmp.open("wb") as f:
                async for chunk in r.aiter_bytes(1024 * 256):
                    f.write(chunk)
    tmp.replace(dest)
    return name


async def _poll_one(task: dict) -> None:
    task_id = task["id"]
    ds_id = task.get("dashscope_task_id")
    if not ds_id:
        return

    if time.time() - task["created_at"] > config.TASK_TIMEOUT_SECONDS:
        await db.update_task(
            task_id, status="FAILED", error="timeout while waiting for DashScope"
        )
        events.publish({"type": "task.updated", "id": task_id})
        return

    try:
        result = await dashscope_client.fetch(ds_id)
    except Exception as e:
        log.exception("fetch error for %s", task_id)
        await db.update_task(task_id, error=f"fetch error: {e}")
        events.publish({"type": "task.updated", "id": task_id})
        return

    new_status = _DASHSCOPE_TO_LOCAL.get(result.get("task_status", ""), "RUNNING")
    fields: dict = {}
    if new_status != task["status"]:
        fields["status"] = new_status
    if new_status != "FAILED" and task.get("error"):
        fields["error"] = None
    if new_status == "SUCCEEDED" and result.get("video_url"):
        fields["result_video_url"] = result["video_url"]
        if not task.get("result_video_filename"):
            try:
                fields["result_video_filename"] = await _download_result(
                    task_id, result["video_url"]
                )
            except Exception as e:
                log.exception("download failed for %s", task_id)
                fields["error"] = f"download failed: {e}"
    if new_status == "FAILED":
        msg = result.get("message") or result.get("code") or "failed"
        fields["error"] = str(msg)

    if fields:
        await db.update_task(task_id, **fields)
        events.publish({"type": "task.updated", "id": task_id})

    if new_status in ("SUCCEEDED", "FAILED"):
        await _cleanup_sources(task)


async def _cleanup_sources(task: dict) -> None:
    """Once DashScope is done with a task, the uploaded source video/image
    are no longer needed — drop them from OSS so the bucket doesn't grow."""
    for field in ("video_filename", "image_filename"):
        key = task.get(field)
        if not key:
            continue
        try:
            await oss_client.delete(key)
        except Exception:
            log.warning("oss delete failed for %s", key, exc_info=True)


async def run_forever() -> None:
    log.info("poller started, interval=%ss", config.POLL_INTERVAL_SECONDS)
    await _sweep_orphan_sources()
    while True:
        try:
            tasks = await db.list_unfinished()
            if tasks:
                await asyncio.gather(
                    *(_poll_one(t) for t in tasks), return_exceptions=True
                )
        except Exception:
            log.exception("poller iteration failed")
        await asyncio.sleep(config.POLL_INTERVAL_SECONDS)


async def _sweep_orphan_sources() -> None:
    """Catch sources left behind by tasks that reached a terminal state
    before the cleanup logic existed."""
    try:
        for task in await db.list_tasks(limit=10000):
            if task.get("status") in ("SUCCEEDED", "FAILED"):
                await _cleanup_sources(task)
    except Exception:
        log.exception("orphan sweep failed")
