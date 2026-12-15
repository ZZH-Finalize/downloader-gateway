from .plugin import *
from .ffprobe import FFProbe


class PluginMain(Main):
    def on_load(self) -> None:
        self.regist_capability(FFProbe)

    def on_unload(self) -> None:
        ...
