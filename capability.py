# capability.py
import log, logging, system_settings
import standard_values as stv

from pathlib import Path
from typing import TYPE_CHECKING, cast, Generic, TypeVar, TypeGuard, Callable, Awaitable
from pydantic import BaseModel, ConfigDict
from abc import abstractmethod, ABC

__all__ = [
    'Capability',
    'CapabilityError',

    'TaskCapability',
    'ServceCapability',

    'ResolveResult',
    'ResolveCapability',
    'ResolveError',

    'PROGRESS_CB',
    'DownloadResult',
    'DownloadCapability',
    'DownloadError',

    'IMPlatformCapability',

    'CapabilityType',
    'TaskCapabilityType',
    'ServiceCapabilityType',

    'VideoResult',
    'AudioResult',
    'StreamNum',
    'ProbeResult',
    'MediaInfo',
    'ProbeCapability',
    'ProbeError',

    'PostProcessCapability',
    'PostProcessError',
    'TranscodingCapability',
    'FileManagerCapability',

    'regist',
    'lookup',
    'unregist',

    'is_task',
    'is_service',
]


if TYPE_CHECKING:
    from plugin import Plugin
    P = TypeVar('P', bound=Plugin)
else:
    P = TypeVar('P')

# 能力基类, 所有的能力都派生于此
class Capability(BaseModel, Generic[P]):
    model_config = ConfigDict(
        arbitrary_types_allowed=True,
    )

    plugin: P

    @property
    def logger(self) -> logging.Logger:
        return self.plugin.logger

class CapabilityError(Exception):
    def __init__(self, message: str):
        super().__init__(message)

# 任务型能力, 指的是在需要时执行一次就退出的能力
class TaskCapability(Capability[P]):
    @abstractmethod
    async def run(self, *args, **kwargs):
        raise NotImplementedError

# 服务型能力, 指的是在后台持续运行的能力
class ServceCapability(Capability[P]):
    @abstractmethod
    async def start(self, *args, **kwargs) -> None:
        raise NotImplementedError

    @abstractmethod
    async def stop(self, *args, **kwargs) -> None:
        raise NotImplementedError

class LinkProcessCapability(TaskCapability[P]):
    link_types: stv.LinkType

class ResolveResult(BaseModel):
    # 解析器是否成功完成解析
    success: bool
    # 链接类型
    link_type: stv.LinkType = stv.LinkType.UNKNOWN
    # 由上级链接解析得到的资源直链, 当解析器不具备下载能力时, 此字段有效
    url: str = ''

# 解析链接和元数据的能力, 在下载前调用一次, 属于任务型能力
class ResolveCapability(LinkProcessCapability[P]):
    @abstractmethod
    async def run(self, url: str, working_dir: Path) -> ResolveResult:
        raise NotImplementedError

class ResolveError(CapabilityError):
    ...

class DownloadResult(BaseModel):
    # 下载器是否成功完成下载
    success: bool
    # 标题
    title: str
    # 平台
    platform: str
    # 作者
    author: str
    # 输出文件路径
    output_path: Path
    # 输出文件名
    output_file: Path

type PROGRESS_CB = Callable[[float | None, float | None, float | None], None]

# 下载能力, 在下载时才会调用一次, 属于任务型能力
class DownloadCapability(LinkProcessCapability[P]):
    @abstractmethod
    async def run(self, url: str, working_dir: Path, progress_cb: PROGRESS_CB) -> DownloadResult:
        raise NotImplementedError

class DownloadError(CapabilityError):
    ...

class StreamNum(BaseModel):
    video: int = 0
    audio: int = 0
    subtitle: int = 0
    attachment: int = 0

class ProbeResultBase(BaseModel):
    container: stv.Container
    size: int
    duration: float
    codec: str
    stream_num: StreamNum

class VideoResult(ProbeResultBase):
    resolution: tuple[int, int]
    bitrate: int

class AudioResult(ProbeResultBase):
    sample_rate: int

type ProbeResult = VideoResult | AudioResult

class MediaInfo(BaseModel):
    title: str
    platform: str
    author: str
    media: ProbeResult

# 探测能力, 用于下载完成后探测文件信息
class ProbeCapability(TaskCapability[P]):
    @abstractmethod
    async def run(self, media_file: Path) -> ProbeResult:
        raise NotImplementedError

class ProbeError(CapabilityError):
    ...

# 后处理能力
class PostProcessCapability(TaskCapability[P]):
    ...

class PostProcessError(CapabilityError):
    ...

class TranscodingCapability(PostProcessCapability[P]):
    @abstractmethod
    async def run(self, media_file: Path) -> None:
        raise NotImplementedError

class FileManagerCapability(PostProcessCapability[P]):
    @abstractmethod
    async def run(self, media_file: Path, info: dict) -> Path:
        raise NotImplementedError

# 消息平台能力, 需要长期运行监听用户发来的消息, 属于服务型能力
class IMPlatformCapability(ServceCapability[P]):
    ...

CapabilityType = TypeVar('CapabilityType', bound=TaskCapability | ServceCapability)
TaskCapabilityType = TypeVar('TaskCapabilityType', bound=TaskCapability)
ServiceCapabilityType = TypeVar('ServiceCapabilityType', bound=ServceCapability)

capability_table: dict[type[Capability], dict[str, Capability]] = {
    ResolveCapability: {},
    DownloadCapability: {},
    IMPlatformCapability: {},
    ProbeCapability: {},
    PostProcessCapability: {},
    FileManagerCapability: {},
    ServceCapability: {},
}

def _get_base(capability: type[Capability]) -> type[Capability] | None:
    for cls in capability.mro():
        if cls in capability_table.keys():
            log.main.info(f'{capability.__name__} is {cls.__name__}')
            return cls
    return None

def regist(plugin_name: str, capability: Capability):
    base = _get_base(type(capability))

    if base is None:
        raise ValueError(f'unable to recognize capability: {capability}')

    capability_table[base][plugin_name] = capability

def lookup(capability: type[CapabilityType], plugin_name: str) -> CapabilityType:
    return cast(CapabilityType, capability_table[capability][plugin_name])

def get_all(capability: type[CapabilityType]) -> dict[str, CapabilityType]:
    return cast(dict[str, CapabilityType], capability_table[capability])

def unregist(plugin_name: str):
    for capability in capability_table.values():
        if plugin_name in capability:
            capability.pop(plugin_name)

def is_type(t: type[CapabilityType]) -> Callable[[Capability], TypeGuard[CapabilityType]]:
    def guard(capability_obj: Capability) -> TypeGuard[CapabilityType]:
        return issubclass(capability_obj.__class__, t)
    return guard

is_task = is_type(TaskCapability)
is_service = is_type(ServceCapability)
