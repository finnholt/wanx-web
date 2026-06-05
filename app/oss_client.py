"""OSS adapter — encapsulates everything DashScope needs (public URL) plus
upload/delete. Public-read bucket: URL is just bucket+endpoint+key, no signing.
"""
import asyncio
from typing import BinaryIO
import oss2
from . import config


def _bucket() -> oss2.Bucket:
    if not (config.OSS_BUCKET and config.OSS_ACCESS_KEY_ID and config.OSS_ACCESS_KEY_SECRET):
        raise RuntimeError("OSS_* env vars are not fully configured")
    auth = oss2.Auth(config.OSS_ACCESS_KEY_ID, config.OSS_ACCESS_KEY_SECRET)
    return oss2.Bucket(auth, f"https://{config.OSS_ENDPOINT}", config.OSS_BUCKET)


def build_object_key(task_id: str, role: str, suffix: str) -> str:
    return f"{config.OSS_PREFIX.lstrip('/')}{task_id}_{role}{suffix}"


def build_public_url(object_key: str) -> str:
    return f"https://{config.OSS_BUCKET}.{config.OSS_ENDPOINT}/{object_key}"


def _put_sync(object_key: str, fileobj: BinaryIO, content_type: str | None) -> None:
    headers = {"Content-Type": content_type} if content_type else None
    _bucket().put_object(object_key, fileobj, headers=headers)


def _delete_sync(object_key: str) -> None:
    try:
        _bucket().delete_object(object_key)
    except oss2.exceptions.NoSuchKey:
        pass


async def put(object_key: str, fileobj: BinaryIO, content_type: str | None = None) -> None:
    await asyncio.to_thread(_put_sync, object_key, fileobj, content_type)


async def delete(object_key: str) -> None:
    await asyncio.to_thread(_delete_sync, object_key)
