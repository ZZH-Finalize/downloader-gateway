# yt-dlp\plugin_main.py
import asyncio

import system_settings
import standard_values as stv

from pathlib import Path
from enum import StrEnum

from plugin import Plugin
from pydantic import BaseModel, Field
from capability import *

class JS_Runtime(StrEnum):
    DENO = 'deno'
    NODE = 'node'
    QUICKJS = 'quickjs'
    BUN = 'bun'

class Flags(BaseModel):
    all: list[str] = Field(description='通用flags', default_factory=list)
    resolver: list[str] = Field(description='解析器flags', default_factory=list)
    downloader: list[str] = Field(description='下载器flags', default_factory=list)

class PlatformFlags(BaseModel):
    all: Flags = Field(
        description='所有平台',
        default_factory=lambda:Flags(
            all=[],
            resolver=[],
            downloader=[
                '-S', 'res,codec:av01',
                '--embed-subs',
                '--embed-thumbnail',
                '--embed-metadata',
                '--embed-chapters',
            ]
        )
    )

    youtube: list[str] = Field(description='youtube', default_factory=list)
    twitter: list[str] = Field(description='twitter', default_factory=list)

class Settings(system_settings.PluginSettings):
    js_runtime: JS_Runtime = Field(default=JS_Runtime.NODE, description='JavaScript运行时')
    cookie_file: Path = Field(default=Path('cookies.txt'), description='Cookie文件')
    container: stv.VideoContainer = Field(default=stv.VideoContainer.MKV, description='容器格式')
    retries: int = Field(default=5, description='重试次数')
    subtitle_formats: str = Field(default='ass/srt/vtt', description='字幕格式')
    subtitle_langs: str = Field(default='zh,en', description='字幕语言')
    audio_format: stv.AudioCodec = Field(default=stv.AudioCodec.OPUS, description='音频格式')

    platform_flags: PlatformFlags = Field(default_factory=PlatformFlags, description='在框架提供的选项之外附加的选项')

class PluginMain(Plugin[Settings]):
    description: str = 'yt-dlp wrapper'
    author: str = 'ZZH-Finalize'
    version: str = '0.0.1'

    settings: Settings = Field(default_factory=Settings)

    def get_proxy_cookie(self) -> list[str]:
        flags = []

        if self.settings.cookie_file.exists():
            cookie_file = self.settings.cookie_file
        else:
            cookie_file = self.storge_path / self.settings.cookie_file

        if cookie_file.exists():
            self.logger.info(f'Using cookies from {cookie_file}')
            flags.extend(['--cookies', cookie_file.resolve().as_posix()])
        else:
            self.logger.warning('No cookies file found')

        if system_settings.network.proxy:
            flags.extend(['--proxy', system_settings.network.proxy])

        return flags

    async def run_process(self, url: str, working_dir: Path, flags: list[str]):
        cmds = ['yt-dlp']
        cmds.extend(self.get_proxy_cookie())
        # 添加所有平台所有组件的flags
        cmds.extend(self.settings.platform_flags.all.all)
        # 添加组件提供的flags
        cmds.extend(flags)
        cmds.append(url)

        self.logger.debug(f'final cmd: {' '.join(cmds)}')

        return await asyncio.subprocess.create_subprocess_exec(
            *cmds,
            cwd = working_dir,
            stdout = asyncio.subprocess.PIPE,
            stderr = asyncio.subprocess.PIPE,
        )

    def on_load(self):
        from .resolver import Resolver
        self.regist_capability(Resolver)

        from .downloader import Downloader
        self.regist_capability(Downloader)

    def on_unload(self):
        ...

