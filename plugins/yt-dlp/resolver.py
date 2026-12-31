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

        # 添加所有平台的flags
        flags.extend(settings.platform_flags.all.resolver)

        proc = None
        try:
            proc = await self.plugin.run_process(url, working_dir, flags)

            if proc.stdout is None:
                self.logger.error('process has no stdout')
                raise ResolveError(f'yt-dlp process error (no stdout)')

            async with asyncio.TaskGroup() as tg:
                stdout_task = tg.create_task(drain(proc.stdout))
                stderr_task = tg.create_task(drain(proc.stderr))

                await proc.wait()

            stdout, stderr = stdout_task.result(), stderr_task.result()

            if proc.returncode != 0:
                raise ResolveError(f'stdout: {stdout}\nstderr: {stderr}')
        finally:
            if proc and proc.returncode is None:
                self.logger.info('terminate yt-dlp')
                proc.terminate()
                await proc.wait()

        try:
            info_file = next(working_dir.glob('*.json'))
        except StopIteration:
            raise ResolveError('ffprobe does not output a json file')

        with open(info_file, 'r') as f:
            info = VideoInfo.model_validate_json(f.read())

        # move info file into plugin tmp path
        task_tmp_path = self.plugin.tmp_path / calc_url_hash(info.url)
        task_tmp_path.mkdir(exist_ok=True)
        info_file.move_into(task_tmp_path)

        return ResolveResult.model_validate(info.model_dump())
