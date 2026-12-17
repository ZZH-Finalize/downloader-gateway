import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

import log, capability, task, system_settings, plugin, worker

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from typing import Callable, Any, Literal
from pydantic import BaseModel, ValidationError

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    # uvicorn 收到信号后会在优雅关闭阶段触发 lifespan shutdown，
    # 早于其重新抛出信号终结进程，因此这里是保存设置的可靠时机
    system_settings.save()

app = FastAPI(lifespan=lifespan)

# 前端构建产物目录 (ui/dist), 由后端直接托管, 无需单独部署静态服务器
UI_DIST_PATH = Path('ui') / 'dist'

class DownloadArgs(BaseModel):
    url: str

class DownloadResponse(BaseModel):
    task_id: str

@app.post(
    '/api/download',
    responses={
        500: {'description': 'invalid settings'}
    },
)
async def download(args: DownloadArgs) -> DownloadResponse:
    log.main.info(f'recive download request: {args.url}')
    _task = await worker.add(args.url)

    return DownloadResponse(task_id=_task.id)

class GetTaskResponse(BaseModel):
    task_id: str
    status: str
    progress: float
    speed: float
    eta: float

@app.get(
    '/api/task',
)
async def get_tasks() -> list[GetTaskResponse]:
    return [
        GetTaskResponse(
            task_id=_task.id,
            status=_task.status,
            progress=_task.progress,
            speed=_task.speed,
            eta=_task.eta,
        ) for _task in task.list()
    ]

@app.get(
    '/api/task/{task_id}',
    responses={
        404: {'description': 'task not found'},
    }
)
async def get_task(task_id: str) -> GetTaskResponse:
    log.main.info(f'get task: {task_id}')
    try:
        _task = task.get(task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail='task not found')
    except Exception as e:
        log.main.error(e)
        raise HTTPException(status_code=500, detail=str(e))

    return GetTaskResponse(
        task_id=_task.id,
        status=_task.status,
        progress=_task.progress,
        speed=_task.speed,
        eta=_task.eta,
    )

@app.delete(
    '/api/task/{task_id}',
    responses={
        404: {'description': 'task not found'},
    }
)
async def cancel_task(task_id: str):
    log.main.info(f'cancel task: {task_id}')
    try:
        _task = task.remove(task_id)
        _task.cancel()
        await _task.notify(f'任务 [{_task.id}] 已取消!')
    except KeyError:
        raise HTTPException(status_code=404, detail='task not found')
    except Exception as e:
        log.main.error(e)
        raise HTTPException(status_code=500, detail=str(e))

class SettingsPatch(BaseModel):
    # 设置项路径, 如 'network/port' 或 'plugins/<id>/xxx'
    path: str
    # 列表类型支持 set/add/del, 非列表类型仅支持 set
    op: Literal['set', 'add', 'del']
    value: Any = None

@app.patch(
    '/api/settings',
    responses={
        400: {'description': 'op not supported for this setting type'},
        404: {'description': 'setting key not found'},
        500: {'description': 'setting value type error or other error'}
    }
)
def modify_settings(patch: SettingsPatch):
    log.main.info(f'modify settings: {patch.path}, op={patch.op}')
    path_part = patch.path.split('/')
    settings_obj = system_settings

    try:
        if path_part[0] == 'plugins':
            plugin_id = path_part[1]
            settings_obj = system_settings.plugins[plugin_id]
            path_part = path_part[2:]

        key = path_part[-1]
        for p in path_part[:-1]:
            settings_obj = getattr(settings_obj, p)

        current = getattr(settings_obj, key)
        if isinstance(current, list):
            if patch.op == 'set':
                # 替换整张表
                if not isinstance(patch.value, list):
                    raise HTTPException(status_code=400, detail='value must be a list')
                setattr(settings_obj, key, patch.value)
            elif patch.op == 'add':
                # 添加表项
                setattr(settings_obj, key, [*current, patch.value])
            else:  # 'del': 按下标删除某一表项
                idx = patch.value
                if not isinstance(idx, int) or not (0 <= idx < len(current)):
                    raise HTTPException(status_code=400, detail='index out of range')
                setattr(settings_obj, key, [v for i, v in enumerate(current) if i != idx])
        else:
            if patch.op != 'set':
                raise HTTPException(
                    status_code=400,
                    detail=f'op {patch.op!r} is only supported for list settings'
                )
            setattr(settings_obj, key, patch.value)
    except HTTPException:
        raise
    except KeyError:
        raise HTTPException(status_code=404, detail='setting key not found')
    except AttributeError:
        raise HTTPException(status_code=404, detail='setting attribute not found')
    except ValidationError:
        raise HTTPException(status_code=500, detail='setting value type error')
    except Exception as e:
        log.main.error(e)
        raise HTTPException(status_code=500, detail=str(e))

    # 修改成功后立即落盘，避免进程被强制终止时丢失配置
    system_settings.save()

class GetSettingsResponse(BaseModel):
    generic: system_settings.GenericSettings
    network: system_settings.NetworkSettings
    resolver: system_settings.ResolverSettings
    downloader: system_settings.DownloaderSettings
    postprocess: system_settings.PostProcessSettings
    plugins: dict[str, Any]

@app.get('/api/settings')
def get_settings() -> GetSettingsResponse:
    return GetSettingsResponse(
        generic=system_settings.generic,
        network=system_settings.network,
        resolver=system_settings.resolver,
        downloader=system_settings.downloader,
        postprocess=system_settings.postprocess,
        plugins=system_settings.plugins
    )

class GetPluginsResponse(BaseModel):
    plugins: list[str]

@app.get('/api/plugins')
def get_plugins() -> GetPluginsResponse:
    return GetPluginsResponse(plugins=list(plugin.all()))

@app.get('/api/schema')
def get_main_schema() -> dict[str, Any]:
    return system_settings.get_schema(None)

@app.get(
    '/api/schema/{plugin_id}',
    responses={
        404: {'description': 'plugin not found'},
    }
)
def get_schema(plugin_id: str) -> dict[str, Any]:
    try:
        schema = system_settings.get_schema(plugin_id)
    except KeyError:
        raise HTTPException(status_code=404, detail='plugin not found')

    return schema

########## 前端页面托管 ##########

if (UI_DIST_PATH / 'assets').is_dir():
    app.mount('/assets', StaticFiles(directory=UI_DIST_PATH / 'assets'), name='assets')

@app.get('/', include_in_schema=False)
@app.get('/{full_path:path}', include_in_schema=False)
async def serve_ui(full_path: str = ''):
    # 未匹配的 /api/* 请求仍返回 404, 避免被前端路由吞掉
    if full_path.startswith('api/'):
        raise HTTPException(status_code=404, detail='not found')

    if not (UI_DIST_PATH / 'index.html').is_file():
        raise HTTPException(status_code=404, detail='ui not built, run `npm run build` in ui/')

    # 静态资源直接返回文件, 其余路径回退到 index.html (支持前端 history 路由)
    file_path = UI_DIST_PATH / full_path
    if full_path and file_path.is_file():
        return FileResponse(file_path)

    return FileResponse(UI_DIST_PATH / 'index.html')

