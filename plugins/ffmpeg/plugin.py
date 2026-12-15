import system_settings

from plugin import Plugin
from pydantic import Field

class Settings(system_settings.PluginSettings):
    ...

class Main(Plugin[Settings]):
    author: str = 'ZZH-Finalize'
    version: str = '0.0.1'
    description: str = 'ffmpeg wrapper'
    settings: Settings = Field(default_factory=Settings)
