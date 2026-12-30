import re, os
import system_settings, dirs
import standard_values as stv

from plugin import Plugin
from pathlib import Path
from capability import *
from pydantic import BaseModel, Field
from enum import StrEnum

class TaskField(StrEnum):
    URL = 'url'
    TITLE = 'title'
    PLATFORM = 'platform'
    AUTHOR = 'author'
    EXT = 'ext'
    DURATION = 'duration'

class MatchOperator(StrEnum):
    # equal
    EQ = 'EQ'
    # not equal
    NEQ = 'NEQ'
    # greater than
    GT = 'GT'
    # less than
    LT = 'LT'
    # greater than or equal to
    GE = 'GE'
    # less than or equal to
    LE = 'LE'
    # contains
    CONTAINS = 'CONTAINS'
    # not contains
    NOT_CONTAINS = 'NOT_CONTAINS'
    # starts with
    STARTS_WITH = 'STARTS_WITH'
    # ends with
    ENDS_WITH = 'ENDS_WITH'
    # regex
    REGEX = 'REGEX'

op_map = {
    MatchOperator.EQ: lambda x, y: x == y,
    MatchOperator.NEQ: lambda x, y: x != y,
    MatchOperator.GT: lambda x, y: int(x) > int(y),
    MatchOperator.LT: lambda x, y: int(x) < int(y),
    MatchOperator.GE: lambda x, y: int(x) >= int(y),
    MatchOperator.LE: lambda x, y: int(x) <= int(y),
    MatchOperator.CONTAINS: lambda x, y: y in x,
    MatchOperator.NOT_CONTAINS: lambda x, y: y not in x,
    MatchOperator.STARTS_WITH: lambda x, y: x.startswith(y),
    MatchOperator.ENDS_WITH: lambda x, y: x.endswith(y),
    MatchOperator.REGEX: lambda x, y: bool(re.search(y, x)),
}

class Match(BaseModel):
    field: TaskField = Field(description='任务信息字段, 通常由探测插件给出')
    op: MatchOperator = Field(description='操作符')
    value: str = Field(description='值')

class Rule(BaseModel):
    path: str = Field(description='当所属的任意一条匹配通过后, 要使用的路径')
    conditions: list[Match] = Field(description='匹配列表')

class Settings(system_settings.PluginSettings):
    fallback_path: str = '{platform}/{author}/{title}'

    rules: list[Rule] = Field(default_factory=list)

class PluginMain(Plugin[Settings]):
    author: str = 'ZZH-Finalize'
    description: str = '文件分类'
    version: str = '0.0.1'

    settings: Settings = Field(default_factory=Settings)

    def on_load(self) -> None:
        self.regist_capability(FileClassifier)

    def on_unload(self) -> None:
        ...

class FileClassifier(FileManagerCapability[PluginMain]):
    def match_rules(self, info_dict: dict):
        for rule in self.plugin.settings.rules:
            for condition in rule.conditions:
                if op_map[condition.op](info_dict[condition.field], condition.value):
                    self.logger.info(f'命中规则: {condition}')
                    return rule.path

    async def run(self, info: ResolveResult):
        info_dict = info.model_dump()
        use_path = self.match_rules(info_dict) or self.plugin.settings.fallback_path

        self.logger.debug(f'info: {info}')
        self.logger.debug(f'use_path: {use_path}')

        if os.path.isabs(use_path):
            final_path = Path(use_path.format(**info_dict))
        else:
            if dirs.MEDIA_PATH is None:
                raise PostProcessError('未设置媒体目录')

            final_path = dirs.MEDIA_PATH / use_path.format(**info_dict)

        final_path.mkdir(parents=True, exist_ok=True)

        return final_path
