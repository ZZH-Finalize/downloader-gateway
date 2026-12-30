import log

from typing import Awaitable, Callable

type CMD_CB = Callable[[list[str]], Awaitable[str|None]]

async def __list_cb(args: list[str]) -> str:
    return '\n'.join(commands.keys())

commands: dict[str, CMD_CB] = {
    'list': __list_cb
}

def add(command: str, callback: CMD_CB):
    log.main.debug(f'regist {command}')

    if command in commands:
        raise KeyError(f'command {command} already registed!')

    commands.update({command: callback})

def has(command: str) -> bool:
    return command in commands

# def get(command: str) -> CMD_CB:
#     return commands[command]

async def exec(command: str, args: list[str]):
    log.main.info(f'execute command {command}({args})')
    return await commands[command](args)

