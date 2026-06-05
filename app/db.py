import time
import aiosqlite
from typing import Optional, Any
from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    video_filename TEXT NOT NULL,
    image_filename TEXT NOT NULL,
    video_url TEXT,
    image_url TEXT,
    result_video_url TEXT,
    result_video_filename TEXT,
    dashscope_task_id TEXT,
    prompt TEXT NOT NULL,
    negative_prompt TEXT NOT NULL,
    resolution TEXT NOT NULL,
    seed INTEGER,
    error TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_created_at ON tasks(created_at);
"""


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA)
        async with db.execute("PRAGMA table_info(tasks)") as cur:
            cols = {row[1] for row in await cur.fetchall()}
        if "result_video_filename" not in cols:
            await db.execute("ALTER TABLE tasks ADD COLUMN result_video_filename TEXT")
        await db.commit()


def _row_to_dict(row: aiosqlite.Row) -> dict[str, Any]:
    return {k: row[k] for k in row.keys()}


async def create_task(task: dict[str, Any]) -> None:
    now = time.time()
    task.setdefault("created_at", now)
    task.setdefault("updated_at", now)
    cols = ",".join(task.keys())
    placeholders = ",".join("?" * len(task))
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"INSERT INTO tasks ({cols}) VALUES ({placeholders})",
            list(task.values()),
        )
        await db.commit()


async def update_task(task_id: str, **fields: Any) -> None:
    if not fields:
        return
    fields["updated_at"] = time.time()
    sets = ",".join(f"{k}=?" for k in fields)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"UPDATE tasks SET {sets} WHERE id=?",
            [*fields.values(), task_id],
        )
        await db.commit()


async def get_task(task_id: str) -> Optional[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)) as cur:
            row = await cur.fetchone()
            return _row_to_dict(row) if row else None


async def list_tasks(limit: int = 200) -> list[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
        ) as cur:
            rows = await cur.fetchall()
            return [_row_to_dict(r) for r in rows]


async def list_unfinished() -> list[dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM tasks WHERE status IN ('PENDING','RUNNING')"
        ) as cur:
            rows = await cur.fetchall()
            return [_row_to_dict(r) for r in rows]


async def delete_task(task_id: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        await db.commit()
