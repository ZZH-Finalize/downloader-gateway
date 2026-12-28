import asyncio

from typing import TYPE_CHECKING, TypeVar

if TYPE_CHECKING:
    from plugin_main import PluginMain
else:
    PluginMain = TypeVar('PluginMain')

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
