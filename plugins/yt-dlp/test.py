import sys
import asyncio
import system_settings, log

from .plugin_main import *
from .downloader import *
from .resolver import *

def progress(a: float | None, b: float | None, c: float | None):
    pass

async def download(url: str):
    plug = PluginMain(name='yt-dlp')
    dl = Downloader(plugin=plug)
    re = Resolver(plugin=plug)

    print(await dl.run(await re.run(url, Path('.')), Path('.'), progress))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(f'Usage: python -m plugins.yt-dlp.test <url>')
        sys.exit(1)

    log.main.setLevel('DEBUG')
    log.plugin.setLevel('DEBUG')
    system_settings.network.proxy = 'http://192.168.2.4:7891'

    asyncio.run(download(sys.argv[1]))
