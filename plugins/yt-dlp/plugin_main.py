# yt-dlp\plugin_main.py
from enum import StrEnum
import asyncio, os
import log, system_settings
import standard_values as stv

from plugin import Plugin
from pydantic import BaseModel, Field, AliasChoices
from pathlib import Path
from capability import *

# import yt_dlp

class VideoInfo(BaseModel):
    id: str
    title: str
    description: str
    channel: str = Field(validation_alias=AliasChoices('channel', 'uploader'))
    ext: str
    platform: str = Field(alias='extractor')

class JS_RUNTIME(StrEnum):
    DENO = 'deno'
    NODE = 'node'
    QUICKJS = 'quickjs'
    BUN = 'bun'

class Settings(system_settings.PluginSettings):
    js_runtime: JS_RUNTIME = Field(default=JS_RUNTIME.NODE, description='JavaScript运行时')
    cookie_file: Path = Field(default=Path('cookies.txt'), description='Cookie文件')
    container: stv.VideoContainer = Field(default=stv.VideoContainer.MKV, description='容器格式')
    retries: int = Field(default=5, description='重试次数')
    debug: bool = Field(default=False, description='调试模式, 相当于传入--verbose')
    subtitle_formats: str = Field(default='ass/srt/vtt', description='字幕格式')
    subtitle_langs: str = Field(default='zh,en', description='字幕语言')
    audio_format: stv.AudioCodec = Field(default=stv.AudioCodec.OPUS, description='音频格式')

    additional_options: list[str] = Field(
        description='在框架提供的选项之外附加的选项',
        default=[
            '-S', 'res,codec:av01',
            '-o', '%(title)s.%(ext)s',
            '--embed-subs',
            '--embed-thumbnail',
            '--embed-metadata',
            '--embed-chapters',
            # '--restrict-filenames',
        ]
    )

def conv_float_safe(v: str) -> float | None:
    try:
        return float(v)
    except ValueError:
        return None

async def pump(logger: log.Logger, stream: asyncio.StreamReader, progress_cb: PROGRESS_CB):
    final_filepath = ''

    while True:
        line = await stream.readline()
        line = line.decode(errors='ignore').strip()
        if not line:
            break

        if line.startswith('progress:'):
            logger.debug(line)
            line = line.removeprefix('progress:')
            progress_part = line.split('|')
            if len(progress_part) == 3:
                percent = conv_float_safe(progress_part[0].removesuffix('%'))
                speed = conv_float_safe(progress_part[1])
                eta = conv_float_safe(progress_part[2])

                progress_cb(percent, speed, eta)
        elif line.startswith('__final_file__:'):
            logger.debug(line)
            final_filepath = line.removeprefix('__final_file__:')
        else:
            logger.info(line)

    return final_filepath

async def drain(stream: asyncio.StreamReader | None):
    if stream is None:
        return None

    msg = ''
    while True:
        line = await stream.readline()
        if not line:
            break

        msg += line.decode(errors='ignore').strip() + '\n'

    return msg

async def exec_and_collect(logger: log.Logger, proc: asyncio.subprocess.Process, progress_cb: PROGRESS_CB):
    if proc.stdout is None:
        proc.terminate()
        logger.error('process has no stdout')
        raise DownloadError(f'yt-dlp process error (no stdout)')

    stream_tasks = [
        asyncio.create_task(pump(logger, proc.stdout, progress_cb)),
        asyncio.create_task(drain(proc.stderr))
    ]

    await proc.wait()

    final_filepath, err_msg = await asyncio.gather(*stream_tasks)

    return proc.returncode, Path(final_filepath), err_msg

class PluginMain(Plugin[Settings]):
    description: str = 'yt-dlp wrapper'
    author: str = 'ZZH-Finalize'
    version: str = '0.0.1'

    settings: Settings = Field(default_factory=Settings)

    def on_load(self):
        self.regist_capability(Downloader)

    def on_unload(self):
        ...

async def run_process(url, working_dir: Path, plugin: PluginMain):
    settings = plugin.settings

    cmds = [
            'yt-dlp',

            # General Options:
            '--js-runtimes', settings.js_runtime.value,
            '--color', 'never',
            '-t', settings.container,
            # '--remote-components', 'ejs:github',

            # '--simulate',
            # '--print', 'after_move:filepath',

            # Network Options:
            # '--proxy', system_settings.network.proxy,

            # Geo-restriction:
            # Video Selection:

            # Download Options:
            '--retries', str(settings.retries),

            # Filesystem Options:
            '--write-info-json',
            # '--write-comments',
            # '--cookies-from-browser', 'edge',
            # '--cache-dir', '.cache',

            # Verbosity and Simulation Options:
            '--progress',
            '--newline',
            '--progress-template', 'download:progress:%(progress._percent_str)s|%(progress.speed)s|%(progress.eta)s',
            '--print', 'after_move:__final_file__:%(filepath)s',

            # Video Format Options:
            # '--format', '',
            # '--audio-multistreams',

            # Subtitle Options:
            # '--write-subs', '--write-auto-subs',
            '--sub-format', settings.subtitle_formats,
            '--sub-langs', settings.subtitle_langs,

            # Authentication Options:

            # Post-Processing Options:
            '--audio-format', settings.audio_format,
            # '--remux-video', 'mkv',
            # '--recode-video', 'av1',
            # '--embed-subs',
            # '--embed-thumbnail',
            # '--embed-metadata',
            # '--embed-chapters',
            # '--embed-info-json',
            # '--ffmpeg-location', '',
            # '--convert-subs', 'srt',

            # SponsorBlock Options:
            # Extractor Options:
        ]

    if settings.debug:
        cmds.append('--verbose')

    if settings.cookie_file.exists():
        cookie_file = settings.cookie_file
    else:
        cookie_file = plugin.storge_path / settings.cookie_file

    if cookie_file.exists():
        plugin.logger.info(f'Using cookies from {cookie_file}')
        cmds.extend(['--cookies', cookie_file.absolute().resolve().as_posix()])
    else:
        plugin.logger.warning('No cookies file found')

    if system_settings.network.proxy:
        cmds.extend(['--proxy', system_settings.network.proxy])

    cmds.extend(settings.additional_options)
    cmds.append(url)

    plugin.logger.debug(cmds)

    return await asyncio.subprocess.create_subprocess_exec(
        *cmds,
        cwd = working_dir,
        stdout = asyncio.subprocess.PIPE,
        stderr = asyncio.subprocess.PIPE,
    )

class Downloader(DownloadCapability[PluginMain]):
    link_types: stv.LinkType = stv.LinkType.HTTPS

    async def run(self, url: str, working_dir: Path, progress_cb: PROGRESS_CB) -> DownloadResult:
        proc = await run_process(url, working_dir, self.plugin)
        returncode, final_file_path, err_msg = await exec_and_collect(self.logger, proc, progress_cb)

        if returncode != 0:
            if err_msg is not None:
                raise DownloadError(err_msg)
            raise DownloadError('Failed to download (no stderr msg)')

        info_file = next(working_dir.glob('*.json'))
        with open(info_file, 'r') as f:
            info = VideoInfo.model_validate_json(f.read())
        os.remove(info_file)

        if not final_file_path.exists():
            self.plugin.logger.info(f'yt-dlp output file {final_file_path} does not exist')
            final_file_path = next(working_dir.glob(f'*.{info.ext}'))

        return DownloadResult(
            success=True,
            output_path=working_dir,
            output_file=final_file_path,
            platform=info.platform,
            author=info.channel,
            title=info.title,
        )
