import asyncio
import log, capability, task, system_settings, plugin, worker

from fastapi import FastAPI, HTTPException
from typing import Callable, Any
from pydantic import BaseModel, ValidationError

app = FastAPI()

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

@app.delete(
    '/api/task/{task_id}',
    responses={
        404: {'description': 'task not found'},
    }
)
def cancel_task(task_id: str):
    log.main.info(f'cancel task: {task_id}')
    try:
        _task = task.remove(task_id)
        _task.cancel()
    except KeyError:
        raise HTTPException(status_code=404, detail='task not found')
    except Exception as e:
        log.main.error(e)
        raise HTTPException(status_code=500, detail=str(e))

@app.patch(
    '/api/settings/{path:path}',
    responses={
        404: {'description': 'setting key not found'},
        500: {'description': 'setting value type error or other error'}
    }
)
def modify_settings(path: str, value: str):
    log.main.info(f'modify settings: {path}')
    path_part = path.split('/')
    settings_obj = system_settings

    try:
        if path_part[0] == 'plugins':
            plugin_id = path_part[1]
            settings_obj = system_settings.plugins[plugin_id]
            path_part = path_part[2:]

        key = path_part[-1]
        for p in path_part[:-1]:
            settings_obj = getattr(settings_obj, p)
        setattr(settings_obj, key, value)
    except KeyError:
        raise HTTPException(status_code=404, detail='setting key not found')
    except AttributeError:
        raise HTTPException(status_code=404, detail='setting attribute not found')
    except ValidationError:
        raise HTTPException(status_code=500, detail='setting value type error')
    except Exception as e:
        log.main.error(e)
        raise HTTPException(status_code=500, detail=str(e))

class GetSettingsResponse(BaseModel):
    generic: system_settings.GenericSettings
    network: system_settings.NetworkSettings
    resolver: system_settings.ResolverSettings
    downloader: system_settings.DownloaderSettings
    plugins: dict[str, Any]

@app.get('/api/settings')
def get_settings() -> GetSettingsResponse:
    return GetSettingsResponse(
        generic=system_settings.generic,
        network=system_settings.network,
        resolver=system_settings.resolver,
        downloader=system_settings.downloader,
        plugins=system_settings.plugins
    )

class GetPluginsResponse(BaseModel):
    plugins: list[str]

@app.get('/api/plugins')
def get_plugins() -> GetPluginsResponse:
    return GetPluginsResponse(plugins=list(plugin.all()))
