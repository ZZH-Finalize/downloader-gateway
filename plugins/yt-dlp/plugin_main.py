# yt-dlp\plugin_main.py

import asyncio, os
import log, system_settings
import standard_values as stv

from plugin import Plugin
from pydantic import BaseModel, Field
from pathlib import Path
from capability import *

# import yt_dlp

class VideoInfo(BaseModel):
    id: str
    title: str
    description: str
    channel: str
    ext: str
    platform: str = Field(alias='extractor')

class Settings(system_settings.PluginSettings):
    js_runtime: str = 'node'
    cookie_file: Path = Path('cookies.txt')
    container: str = 'mkv'
    retries: int = 5
    debug: bool = False
    subtitle_formats: str = 'ass/srt/best'
    subtitle_langs: str = 'zh'
    audio_format: str = 'opus'

    additional_options: list[str] = [
        '--restrict-filenames',
        '-o', '%(title)s.%(ext)s',
        '--embed-subs',
        '--embed-thumbnail',
        '--embed-metadata',
        '--embed-chapters',
    ]

def conv_float_safe(v: str) -> float | None:
    try:
        return float(v)
    except ValueError:
        return None

async def pump(logger: log.Logger, stream: asyncio.StreamReader | None, progress_cb: PROGRESS_CB):
    if stream is None:
        return

    while True:
        line = await stream.readline()
        line = line.decode(errors='ignore').strip()
        if not line:
            return

        if line.startswith('progress:'):
            logger.debug(line)
            line = line.removeprefix('progress:')
            progress_part = line.split('|')
            if len(progress_part) == 3:
                percent = conv_float_safe(progress_part[0].removesuffix('%'))
                speed = conv_float_safe(progress_part[1])
                eta = conv_float_safe(progress_part[2])

                progress_cb(percent, speed, eta)
        else:
            logger.info(line)

async def drain(stream: asyncio.StreamReader | None):
    if stream is None:
        return None

    msg = ''
    while True:
        line = await stream.readline()
        if not line:
            break

        msg += line.decode(errors='ignore').strip()

    return msg

async def exec_and_collect(logger: log.Logger, proc: asyncio.subprocess.Process, progress_cb: PROGRESS_CB):
    stream_tasks = [
        asyncio.create_task(pump(logger, proc.stdout, progress_cb)),
        asyncio.create_task(drain(proc.stderr))
    ]

    await proc.wait()

    _, err_msg = await asyncio.gather(*stream_tasks)

    return proc.returncode, err_msg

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
            '--js-runtimes', settings.js_runtime,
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

            # Video Format Options:
            # '--format', '',
            # '--audio-multistreams',

            # Subtitle Options:
            '--write-subs', '--write-auto-subs',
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
        returncode, err_msg = await exec_and_collect(self.logger, proc, progress_cb)

        if returncode != 0:
            if err_msg is not None:
                raise DownloadError(err_msg)
            raise DownloadError('Failed to download (no stderr msg)')

        info_file = next(working_dir.glob(f'*.json'))
        with open(info_file, 'r') as f:
            info = VideoInfo.model_validate_json(f.read())
        os.remove(info_file)

        return DownloadResult(
            success=True,
            output_path=working_dir,
            output_file=working_dir / f'{info.title}.{info.ext}',
            platform=info.platform,
            author=info.channel,
            title=info.title,
        )
