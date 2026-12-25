from ast import While
import asyncio
from tkinter import N, W
import system_settings, dirs

from plugin import Plugin
from pathlib import Path
from capability import *
from pydantic import BaseModel, Field

class Settings(system_settings.PluginSettings):
    url: str = Field(default='http://127.0.0.1:8088', description='cookiecloud服务器url')
    uuid: str = Field(default='', description='浏览器插件生成的UUID')
    password: str = Field(default='', description='加密/解密密钥')
    retry: int = Field(default=3, description='失败重试')
    period: int = Field(default=10, description='更新周期(分钟)')
    domains: list[str] = Field(
        description='要同步到文件内的域名列表',
        default=[
            '.youtube.com'
        ]
    )

class PluginMain(Plugin[Settings]):
    author: str = 'ZZH-Finalize'
    description: str = '使用cookiecloud同步cookie'
    version: str = '0.0.1'

    settings: Settings = Field(default_factory=Settings)

    def on_load(self) -> None:
        url, uuid, password = self.settings.url, self.settings.uuid, self.settings.password

        if url == '' or uuid == '' or password == '':
            self.logger.warning(f'请补全以下设置项后重启: url: {url}, uuid: {uuid}, password: {password}')
            return

        self.regist_capability(CookieSync, sync_task=None)

    def on_unload(self) -> None:
        ...

def cookie_to_netscape_line(c: dict) -> str:
    domain = c.get('domain', '')
    flag = 'TRUE' if domain.startswith('.') else 'FALSE'
    path = c.get('path') or '/'
    secure = 'TRUE' if c.get('secure') else 'FALSE'
    expiration = 0 if c.get('session') else int(float(c.get('expirationDate') or 0))
    name = str(c.get('name', '')).replace('\t', ' ').replace('\n', ' ')
    value = str(c.get('value', '')).replace('\t', ' ').replace('\n', ' ')
    return '\t'.join([domain, flag, path, secure, str(expiration), name, value]) + '\n'

async def sync_cookie(plugin: PluginMain):
    from PyCookieCloud import PyCookieCloud
    retry_count = 0
    while True:
        settings = plugin.settings
        logger = plugin.logger
        url, uuid, password = settings.url, settings.uuid, settings.password

        if url == '' or uuid == '' or password == '':
            logger.warning(f'skip cookie sync because of: url: {url}, uuid: {uuid}, password: {password}')
            break

        client = PyCookieCloud(url, uuid, password)
        data = client.get_decrypted_data()

        logger.debug(f'cookie data: {data}')

        if data is None:
            sleep = 5

            if retry_count < settings.retry:
                retry_count += 1
                logger.info('failed to fetch cookie data retry:', retry_count)
            else:
                retry_count = 0
                sleep = settings.period * 60
                logger.info(f'failed to fetch cookie data after {settings.retry} times, sleep: {sleep} seconds')

            await asyncio.sleep(sleep)
            continue

        lines = ['# Netscape HTTP Cookie File\n']
        for domain in settings.domains:
            if domain in data:
                logger.info(f'write {domain} cookies')
                for c in data[domain]:
                    lines.append(cookie_to_netscape_line(c))
            else:
                logger.warning(f'{domain} is requested but server has no data')

        with open(plugin.tmp_path / 'cookies.txt', 'w') as f:
            f.writelines(lines)

        logger.info('successfully sync cookie from cookiecloud server')

        await asyncio.sleep(settings.period * 60)

class CookieSync(ServceCapability[PluginMain]):
    sync_task: asyncio.Task | None

    async def start(self) -> None:
        self.sync_task = asyncio.create_task(sync_cookie(self.plugin))

    async def stop(self) -> None:
        if self.sync_task is not None:
            self.sync_task.cancel()
            self.sync_task = None
