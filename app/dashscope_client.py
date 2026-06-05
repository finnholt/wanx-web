import asyncio
from http import HTTPStatus
from typing import Any
import dashscope
from dashscope import VideoSynthesis
from . import config

dashscope.base_http_api_url = config.DASHSCOPE_BASE_URL


def _submit_sync(
    video_url: str,
    image_url: str,
    prompt: str,
    negative_prompt: str,
    resolution: str,
    seed: int | None,
) -> dict[str, Any]:
    media = [
        {"type": "video", "url": video_url},
        {"type": "reference_image", "url": image_url},
    ]
    kwargs: dict[str, Any] = dict(
        api_key=config.DASHSCOPE_API_KEY,
        model=config.MODEL,
        media=media,
        resolution=resolution,
        prompt_extend=False,
        watermark=False,
        audio_setting="origin",
        prompt=prompt,
        negative_prompt=negative_prompt,
    )
    if seed is not None:
        kwargs["seed"] = seed
    rsp = VideoSynthesis.async_call(**kwargs)
    if rsp.status_code != HTTPStatus.OK:
        raise RuntimeError(
            f"submit failed: status={rsp.status_code} code={rsp.code} message={rsp.message}"
        )
    return {"task_id": rsp.output.task_id, "task_status": rsp.output.task_status}


def _fetch_sync(dashscope_task_id: str) -> dict[str, Any]:
    rsp = VideoSynthesis.fetch(task=dashscope_task_id, api_key=config.DASHSCOPE_API_KEY)
    if rsp.status_code != HTTPStatus.OK:
        raise RuntimeError(
            f"fetch failed: status={rsp.status_code} code={rsp.code} message={rsp.message}"
        )
    # dashscope's output is a dict subclass that turns BOTH attr and item
    # access into KeyError on missing keys (even hasattr fails). Convert to a
    # plain dict via isinstance, not getattr/hasattr.
    out = rsp.output
    if isinstance(out, dict):
        data: dict[str, Any] = dict(out)
    elif out is None:
        data = {}
    else:
        data = {}
        for k in ("task_status", "video_url", "code", "message"):
            try:
                data[k] = getattr(out, k, None)
            except KeyError:
                data[k] = None
    result: dict[str, Any] = {
        "task_status": data.get("task_status") or "UNKNOWN",
        "video_url": data.get("video_url"),
    }
    if data.get("code"):
        result["code"] = data["code"]
    if data.get("message"):
        result["message"] = data["message"]
    return result


async def submit(
    video_url: str,
    image_url: str,
    prompt: str,
    negative_prompt: str,
    resolution: str,
    seed: int | None,
) -> dict[str, Any]:
    return await asyncio.to_thread(
        _submit_sync, video_url, image_url, prompt, negative_prompt, resolution, seed
    )


async def fetch(dashscope_task_id: str) -> dict[str, Any]:
    return await asyncio.to_thread(_fetch_sync, dashscope_task_id)


def _cancel_sync(dashscope_task_id: str) -> bool:
    rsp = VideoSynthesis.cancel(task=dashscope_task_id, api_key=config.DASHSCOPE_API_KEY)
    return rsp.status_code == HTTPStatus.OK


async def cancel(dashscope_task_id: str) -> bool:
    return await asyncio.to_thread(_cancel_sync, dashscope_task_id)
