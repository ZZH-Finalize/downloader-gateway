import asyncio
import system_settings, dirs

from plugin import Plugin
from pathlib import Path
from capability import *
from pydantic import BaseModel, Field
from PyCookieCloud import PyCookieCloud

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

def cookie_to_netscape_line(c: dict) -> str:
    domain = c.get('domain', '')
    flag = 'TRUE' if domain.startswith('.') else 'FALSE'
    path = c.get('path') or '/'
    secure = 'TRUE' if c.get('secure') else 'FALSE'
    expiration = 0 if c.get('session') else int(float(c.get('expirationDate') or 0))
    name = str(c.get('name', '')).replace('\t', ' ').replace('\n', ' ')
    value = str(c.get('value', '')).replace('\t', ' ').replace('\n', ' ')
    return '\t'.join([domain, flag, path, secure, str(expiration), name, value]) + '\n'

class PluginMain(Plugin[Settings]):
    author: str = 'ZZH-Finalize'
    description: str = '使用cookiecloud同步cookie'
    version: str = '0.0.1'

    settings: Settings = Field(default_factory=Settings)

    async def sync_once(self):
        settings = self.settings
        logger = self.logger
        retry_count = 0
        url, uuid, password = settings.url, settings.uuid, settings.password

        if url == '' or uuid == '' or password == '':
            msg = f'skip cookie sync because of: url: {url}, uuid: {uuid}, password: {password}'
            logger.warning(msg)
            raise CapabilityError(msg)

        client = PyCookieCloud(url, uuid, password)
        data = client.get_decrypted_data()

        # logger.debug(f'cookie data: {data}')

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
            return

        lines = ['# Netscape HTTP Cookie File\n']
        for domain in settings.domains:
            if domain in data:
                logger.info(f'write {domain} cookies')
                for c in data[domain]:
                    lines.append(cookie_to_netscape_line(c))
            else:
                logger.warning(f'{domain} is requested but server has no data')

        with open(self.tmp_path / 'cookies.txt', 'w') as f:
            f.writelines(lines)

        logger.info('successfully sync cookie from cookiecloud server')

    async def sync_cmd(self, args: list[str]):
        await self.sync_once()

    def on_load(self) -> None:
        url, uuid, password = self.settings.url, self.settings.uuid, self.settings.password

        if url == '' or uuid == '' or password == '':
            self.logger.warning(f'请补全以下设置项后重启: url: {url}, uuid: {uuid}, password: {password}')
            return

        self.regist_capability(CookieSync, sync_task=None)
        self.regist_command('sync-cookie', self.sync_cmd)

    def on_unload(self) -> None:
        ...

class CookieSync(ServceCapability[PluginMain]):
    _sync_task: asyncio.Task | None = None

    async def sync_task(self):
        while True:
            try:
                await self.plugin.sync_once()
            except:
                self.logger.exception(f'cookie同步出现异常, 已停止同步')
                break
            await asyncio.sleep(self.plugin.settings.period * 60)

    async def start(self) -> None:
        self._sync_task = asyncio.create_task(self.sync_task())

    async def stop(self) -> None:
        if self._sync_task is not None:
            self._sync_task.cancel()
            self._sync_task = None
