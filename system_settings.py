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
        extra='forbid',
        validate_assignment=True
    )

# 插件设置项
class PluginSettings(BaseSettings):
    model_config = SettingsConfigDict(
        extra='forbid',
        validate_assignment=True,
    )

    def __init_subclass__(cls, *args, **kwargs):
        super().__init_subclass__(*args, **kwargs)

        cls.__plugin_name = Path(inspect.getfile(cls)).parent.name
        cls.__config_file = dirs.PLUGIN_SETTINGS_PATH / f'{cls.__plugin_name}.yaml'
        cls.__schema_file = dirs.PLUGIN_SETTINGS_PATH / f'{cls.__plugin_name}-schema.json'

    @classmethod
    def settings_customise_sources(cls, settings_cls: Type[BaseSettings],
                                   init_settings: PydanticBaseSettingsSource,
                                   *args, **kwargs):
        return (
            YamlConfigSettingsSource(settings_cls, yaml_file=cls.__config_file),
            init_settings,
        )

    def gen_schema(self):
        with open(self.__schema_file, 'w', encoding='utf-8') as f:
            json.dump(self.model_json_schema(), f)

    def save(self):
        yaml = YAML()
        yaml.indent(mapping=2, sequence=4, offset=2)
        yaml.preserve_quotes = True
        with open(self.__config_file, 'w', encoding='utf-8') as f:
            yaml.dump(self.model_dump(mode='json'), f)

class GenericSettings(Settings):
    keep_files_when_failed: bool = True

class NetworkSettings(Settings):
    port: int = 7000
    proxy: str = ''

class ResolverSettings(Settings):
    ids: list[str] = ['yt-dlp']

class DownloaderSettings(Settings):
    https: str = 'yt-dlp'
    magnet: str = 'qbittorrent'
    ftp: str = ''

class PostProcessSettings(Settings):
    file_manager: str = 'classify'
    transcoding: str = 'ffmpeg'

class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        extra='forbid',
        validate_assignment=True,
        yaml_file=dirs.SETTINGS_FILE
    )

    generic: GenericSettings = Field(default_factory=GenericSettings)
    network: NetworkSettings = Field(default_factory=NetworkSettings)
    resolver: ResolverSettings = Field(default_factory=ResolverSettings)
    downloader: DownloaderSettings = Field(default_factory=DownloaderSettings)
    postprocess: PostProcessSettings = Field(default_factory=PostProcessSettings)

    @classmethod
    def settings_customise_sources(cls, settings_cls: Type[BaseSettings],
                                    init_settings: PydanticBaseSettingsSource,
                                    *args, **kwargs):
        return (YamlConfigSettingsSource(settings_cls), init_settings)

    def gen_schema(self):
        with open(dirs.SETTINGS_SCHEMA_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.model_json_schema(), f)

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
plugins: dict[str, Any] = {}

def gen_schema():
    __app.gen_schema()

def save():
    __app.save()
    for plugin in plugins.values():
        plugin.save()
