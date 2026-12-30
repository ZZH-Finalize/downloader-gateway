import aiosqlite
import log, dirs

from datetime import datetime
from pathlib import Path
from pydantic import BaseModel

class DownloadHistory(BaseModel):
    url: str
    file_path: Path
    created_at: datetime
    finished_at: datetime

_DB_PATH = dirs.SHARED_PATH / 'history.db'
_conn: aiosqlite.Connection | None = None

async def open() -> None:
    """打开数据库连接并建表（幂等）。"""
    global _conn
    if _conn is not None:
        return
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    log.main.debug('Opening history database: %s', _DB_PATH)
    _conn = await aiosqlite.connect(_DB_PATH)
    await _conn.execute(
        'CREATE TABLE IF NOT EXISTS history ('
        'key TEXT PRIMARY KEY, '
        'data TEXT NOT NULL)'
    )
    await _conn.commit()

async def close() -> None:
    """关闭数据库连接。"""
    global _conn
    if _conn is not None:
        log.main.debug('Closing history database: %s', _DB_PATH)
        await _conn.close()
        _conn = None

async def _get_conn() -> aiosqlite.Connection:
    if _conn is None:
        await open()
    assert _conn is not None
    return _conn

async def get(key: str) -> DownloadHistory | None:
    """按 key 读取记录，不存在时返回 None。"""
    log.main.debug('Getting history entry: %s', key)
    conn = await _get_conn()
    async with conn.execute(
        'SELECT data FROM history WHERE key = ?', (key,)
    ) as cursor:
        row = await cursor.fetchone()
    if row is None:
        return None
    return DownloadHistory.model_validate_json(row[0])

async def put(key: str, item: DownloadHistory) -> None:
    """写入记录，key 已存在时覆盖。"""
    log.main.debug('Putting history entry: %s', key)
    conn = await _get_conn()
    await conn.execute(
        'INSERT INTO history (key, data) VALUES (?, ?) '
        'ON CONFLICT(key) DO UPDATE SET data = excluded.data',
        (key, item.model_dump_json()),
    )
    await conn.commit()

async def delete(key: str) -> bool:
    """删除记录，返回是否实际删除了记录。"""
    log.main.debug('Deleting history entry: %s', key)
    conn = await _get_conn()
    cursor = await conn.execute(
        'DELETE FROM history WHERE key = ?', (key,)
    )
    await conn.commit()
    return cursor.rowcount > 0

async def exists(key: str) -> bool:
    """判断 key 是否存在。"""
    log.main.debug('Checking history entry existence: %s', key)
    conn = await _get_conn()
    async with conn.execute(
        'SELECT 1 FROM history WHERE key = ?', (key,)
    ) as cursor:
        return await cursor.fetchone() is not None
