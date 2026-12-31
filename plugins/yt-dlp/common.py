import asyncio

from typing import TYPE_CHECKING, TypeVar

if TYPE_CHECKING:
    from plugin_main import PluginMain
else:
    PluginMain = TypeVar('PluginMain')

from hashlib import md5 as hash_func

def calc_url_hash(url: str) -> str:
    return hash_func(url.encode('utf-8')).hexdigest()[:16]

async def display(stream: asyncio.StreamReader | None):
    if stream is None:
        return None
    while True:
        line = await stream.readline()
        if not line:
            break

        print(line)

async def drain(stream: asyncio.StreamReader | None):
    if stream is None:
        return None

    msg = ''
    while True:
        line = await stream.readline()
        if not line:
            break

        msg += line.decode(errors='ignore').strip() + '\n'

    return msg
