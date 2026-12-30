import asyncio
import log, dirs

from typing import Any, Callable, Awaitable
from pathlib import Path
from datetime import datetime
from standard_values import *
from capability import ResolveResult, DownloadResult, ProbeResult
from hashlib import md5 as hash_func

type NotifyCB = Callable[[str], Awaitable]

class Task:
    def __init__(self, url: str, id: str):
        # 初始属性
        self.url = url
        self.id = id
        self.status = TaskStatus.CREATED
        self.working_dir = dirs.TASK_WORKING_PATH / self.id
        self.working_dir.mkdir(exist_ok=True)
        self.target_dir = Path()
        self.created_at: datetime = datetime.now()

        # 运行时数据 & 状态
        self._notify: NotifyCB | None = None
        self.resolved_info: ResolveResult | None = None
        self.download_info: DownloadResult | None = None
        self.media_info: ProbeResult | None = None

        # 百分比进度
        self.progress = 0.0
        # Bytes/s
        self.speed = 0.0
        # 剩余时间(单位: 秒)
        self.eta = 0.0
        # 工作协程
        self.worker: asyncio.Task | None = None

    def __del__(self):
        self.cancel()

    def hash(self):
        assert self.resolved_info is not None
        return hash_func(self.resolved_info.url.encode('utf-8')).hexdigest()

    async def notify(self, message: str):
        message = f'任务 [{self.id}] ' + message
        log.main.info(message)

        if self._notify is None:
            return

        try:
            await self._notify(message)
        except Exception as e:
            log.main.exception(f'任务 [{self.id}] 通知失败')

    def update_progress(self, progress: float | None, speed: float | None, eta: float | None):
        if progress is not None:
            self.progress = progress

        if speed is not None:
            self.speed = speed

        if eta is not None:
            self.eta = eta

    def cancel(self):
        if self.worker is not None:
            self.worker.cancel()
            self.worker = None

task_map: dict[str, Task] = {}

def add(url: str, notify: NotifyCB | None = None) -> Task:
    task_id = hash_func(url.encode('utf-8')).hexdigest()[:16]

    if task_id in task_map:
        log.main.info(f'任务已存在: {task_id}({url})')
        return task_map[task_id]

    task = Task(url, task_id)
    task._notify = notify

    task_map[task_id] = task

    return task

def get(task_id: str) -> Task:
    if task_id not in task_map:
        log.main.warning(f'任务 [{task_id}] 不存在')
        raise KeyError(task_id)

    return task_map[task_id]

def remove(task_id: str):
    if task_id not in task_map:
        log.main.warning(f'任务 [{task_id}] 不存在')
        raise KeyError(task_id)

    return task_map.pop(task_id)

def list():
    return task_map.values()

