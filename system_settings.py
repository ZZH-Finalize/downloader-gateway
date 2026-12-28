from ast import TypeVar
import inspect, dirs, json
from typing_extensions import Unpack

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict, YamlConfigSettingsSource, PydanticBaseSettingsSource
from typing import Any, Type
from pathlib import Path
from ruamel.yaml import YAML

__all__ = [
    'Settings',
    'PluginSettings',
    # 'NetworkSettings',
    # 'ResolverSettings',
    # 'DownloaderSettings',
    'network',
    'resolver',
    'downloader',
    'plugins',
]

# 系统设置项
class Settings(BaseModel):
    model_config = ConfigDict(
        extra='ignore',
        validate_assignment=True
    )

# 插件设置项
class PluginSettings(BaseSettings):
    model_config = SettingsConfigDict(
        extra='ignore',
        validate_assignment=True,
    )

    def __init_subclass__(cls, *args, **kwargs):
        super().__init_subclass__(*args, **kwargs)

        cls.__plugin_name = Path(inspect.getfile(cls)).parent.name
        cls.__config_file = dirs.PLUGIN_SETTINGS_PATH / f'{cls.__plugin_name}.yaml'

    @classmethod
    def settings_customise_sources(cls, settings_cls: Type[BaseSettings],
                                   init_settings: PydanticBaseSettingsSource,
                                   *args, **kwargs):
        return (
            YamlConfigSettingsSource(settings_cls, yaml_file=cls.__config_file),
            init_settings,
        )

    def save(self):
        yaml = YAML()
        yaml.indent(mapping=2, sequence=4, offset=2)
        yaml.preserve_quotes = True
        with open(self.__config_file, 'w', encoding='utf-8') as f:
            yaml.dump(self.model_dump(mode='json'), f)

class GenericSettings(Settings):
    keep_files_when_failed: bool = Field(default=False, description='任务失败后保留任务目录')

class NetworkSettings(Settings):
    host: str = Field(default='0.0.0.0', description='主机监听地址')
    proxy: str = Field(default='', description='代理地址(http://xxx:xxx 或 socks5://xxx:xxx)')

class ResolverSettings(Settings):
    ids: list[str] = Field(
        description='解析器列表, 框架收到自身无法解析的链接时会逐个调用',
        default=['yt-dlp']
    )

class DownloaderSettings(Settings):
    https: str = Field(default='yt-dlp', description='https前缀的链接由哪个插件处理')
    magnet: str = Field(default='qbittorrent', description='magnet前缀的链接由哪个插件处理')
    ftp: str = Field(default='ftp', description='ftp前缀的链接由哪个插件处理')

class PostProcessSettings(Settings):
    file_manager: str = Field(default='classify', description='使用哪个插件整理文件')
    transcoding: str = Field(default='ffmpeg', description='使用哪个插件转码')

class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        # extra='forbid',
        validate_assignment=True,
        yaml_file=dirs.SETTINGS_FILE
    )

    generic: GenericSettings = Field(default_factory=GenericSettings, description='一般设置')
    network: NetworkSettings = Field(default_factory=NetworkSettings, description='网络相关设置')
    resolver: ResolverSettings = Field(default_factory=ResolverSettings, description='解析器设置')
    downloader: DownloaderSettings = Field(default_factory=DownloaderSettings, description='下载器设置')
    postprocess: PostProcessSettings = Field(default_factory=PostProcessSettings, description='后处理设置')

    @classmethod
    def settings_customise_sources(cls, settings_cls: Type[BaseSettings],
                                    init_settings: PydanticBaseSettingsSource,
                                    *args, **kwargs):
        return (YamlConfigSettingsSource(settings_cls), init_settings)

    def save(self):
        yaml = YAML()
        yaml.indent(mapping=2, sequence=4, offset=2)
        yaml.preserve_quotes = True
        with open(dirs.SETTINGS_FILE, 'w', encoding='utf-8') as f:
            yaml.dump(self.model_dump(mode='json'), f)

__app: AppSettings = AppSettings()

generic = __app.generic
network = __app.network
resolver = __app.resolver
downloader = __app.downloader
postprocess = __app.postprocess

plugins: dict[str, PluginSettings] = {}

def save():
    __app.save()
    for plugin in plugins.values():
        plugin.save()

def get_schema(plugin_id: str | None) -> dict[str, Any]:
    if plugin_id is None:
        return __app.model_json_schema()
    else:
        return plugins[plugin_id].model_json_schema()
