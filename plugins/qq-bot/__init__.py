# qq-bot\__init__.py

import asyncio
import log, system_settings, worker
import standard_values as stv

from plugin import Plugin
from pathlib import Path
from capability import *
from pydantic import Field

from async_event_bus import EventContext
from qbotsdk import Bot
from qbotsdk.model.event import C2CMessageCreate

class Settings(system_settings.PluginSettings):
    app_id: str = Field(default_factory=str, description='qq机器人的appId')
    app_secret: str = Field(default_factory=str, description='qq机器人的appSecret')

class PluginMain(Plugin[Settings]):
    description: str = '提供QQ机器人接入能力'
    author: str = 'ZZH-Finalize'
    version: str = '0.0.1'

    settings: Settings = Field(default_factory=Settings)

    def on_load(self):
        if self.settings.app_id == '' or self.settings.app_secret == '':
            self.logger.error('请填写app_id和app_secret')
            return

        self.regist_capability(QQPlatform, bot=Bot(app_id=self.settings.app_id,
                                       app_secret=self.settings.app_secret))

    def on_unload(self):
        ...

class QQPlatform(IMPlatformCapability[PluginMain]):
    bot: Bot

    async def start(self) -> None:
        @self.bot.on(C2CMessageCreate)
        async def on_c2c(ctx: EventContext[C2CMessageCreate]) -> None:
            event = ctx.event
            if event is None:
                self.logger.warning(f'event为空: {ctx}')
                return

            if event.ark_data is not None:
                await event.reply('不支持小程序')
                self.logger.debug(f'event.ark_data: {event.ark_data}')
                return

            if event.content is None:
                self.logger.warning('content为空')
                return

            self.logger.info(f'QQ平台发来: {event.content}')
            task = await worker.add(event.content, notify=event.reply)
            await event.reply(f'已添加任务 [{task.id}]')

        await self.bot.start()

    async def stop(self) -> None:
        await self.bot.stop()
