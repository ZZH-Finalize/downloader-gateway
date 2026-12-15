from __future__ import annotations

import logging
from logging import Logger
from logging.handlers import TimedRotatingFileHandler
import sys, os, dirs
from typing import IO, Optional, Union
from pathlib import Path

__all__ = ['LOG_FORMAT', 'logging', 'main', 'plugin']

os.makedirs(dirs.LOG_PATH, exist_ok=True)

#: 统一日志格式: [时间][级别][类别]: 消息
LOG_FORMAT = "[%(asctime)s][%(levelname)s][%(name)s]: %(message)s"
LOG_DATEFMT = '%Y/%m/%d %H:%M:%S'
backupCount = 7

formatter = logging.Formatter(LOG_FORMAT, datefmt=LOG_DATEFMT)

main = logging.getLogger('framework')
main.setLevel(logging.INFO)
main.propagate = False
hdlr = logging.StreamHandler(sys.stdout)
hdlr.setFormatter(formatter)
main.addHandler(hdlr)

file_handler = TimedRotatingFileHandler(
    dirs.LOG_PATH / 'framework.log',
    when='midnight',
    backupCount=backupCount,
    encoding='utf-8'
)
file_handler.setFormatter(formatter)
main.addHandler(file_handler)

plugin = logging.getLogger('plugin')
plugin.setLevel(logging.INFO)
plugin.propagate = False

hdlr = logging.StreamHandler(sys.stdout)
hdlr.setFormatter(formatter)
plugin.addHandler(hdlr)


def new(name: str, log_path: Path) -> logging.Logger:
    logger = plugin.getChild(name)
    log_path.mkdir(exist_ok=True)
    file_handler = TimedRotatingFileHandler(
        log_path / f'{name}.log',
        when='midnight',
        backupCount=backupCount,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
