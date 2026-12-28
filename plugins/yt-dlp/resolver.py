import asyncio, os
import standard_values as stv

from pydantic import BaseModel, Field, AliasChoices
from pathlib import Path
from capability import *
from .common import *

class VideoInfo(BaseModel):
    id: str
    url: str = Field(validation_alias='webpage_url')
    title: str
    description: str
    author: str = Field(validation_alias=AliasChoices('channel', 'uploader'))
    ext: str
    platform: str = Field(validation_alias='extractor')
    # 时长(秒)
    duration: float
    width: int
    height: int

class Resolver(ResolveCapability[PluginMain]):
    link_types: stv.LinkType = stv.LinkType.HTTPS

    async def run(self, url: str, working_dir: Path) -> ResolveResult:
        settings = self.plugin.settings

        flags = [
            '--js-runtimes', settings.js_runtime.value,
            '--color', 'never',

            '--retries', str(settings.retries),

            '--write-info-json',
            '--skip-download'
        ]

        proc = await self.plugin.run_process(url, working_dir, flags)

        if proc.stdout is None:
            proc.terminate()
            self.logger.error('process has no stdout')
            raise ResolveError(f'yt-dlp process error (no stdout)')

        stream_tasks = [
            asyncio.create_task(drain(proc.stdout)),
            asyncio.create_task(drain(proc.stderr))
        ]

        await proc.wait()
        stdout, stderr = await asyncio.gather(*stream_tasks)

        if proc.returncode != 0:
            raise ResolveError(f'stdout: {stdout}\nstderr: {stderr}')

        info_file = next(working_dir.glob('*.json'))
        with open(info_file, 'r') as f:
            info = VideoInfo.model_validate_json(f.read())
        os.remove(info_file)

        return ResolveResult.model_validate(info.model_dump())
