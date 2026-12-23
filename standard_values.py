from enum import StrEnum, IntEnum, Flag, FlagBoundary
from pydantic import BaseModel


class ResourceType(StrEnum):
    """资源类型"""

    VIDEO = 'video'
    AUDIO = 'audio'
    FILE = 'file'  # 磁力链接、普通文件、压缩包等第一版均视为文件任务

class LinkType(Flag):
    """链接类型"""

    UNKNOWN = 0 # 无法解析
    HTTPS = 1 << 1  # 普通 HTTP/HTTPS 直链
    FTP = 1 << 2  # ftp 链接
    MAGNET = 1 << 3  # 磁力链接

class VideoContainer(StrEnum):
    """视频容器格式"""
    MP4 = 'mp4'
    MKV = 'mkv'
    WEBM = 'webm'
    FLV = 'flv'
    TS = 'ts'

class AudioContainer(StrEnum):
    """音频容器格式"""
    MP3 = 'mp3'
    M4A = 'm4a'
    FLAC = 'flac'

type Container = VideoContainer | AudioContainer

class VideoCodec(StrEnum):
    """视频编码"""

    AVC = 'avc'
    HEVC = 'hevc'
    AV1 = 'av1'
    VP9 = 'vp9'

class AudioCodec(StrEnum):
    """音频编码"""

    AAC = 'aac'
    MP3 = 'mp3'
    OPUS = 'opus'
    FLAC = 'flac'
    AC3 = 'ac3'

class TaskStatus(StrEnum):
    """任务状态"""

    CREATED = 'created'  # 已创建
    PARSING = 'parsing'  # 解析中
    DOWNLOADING = 'downloading'  # 下载中
    PROBING = 'probing'  # 探测中
    POST_PROCESSING = 'post_processing'  # 后处理中
    ARCHIVING = 'archiving'  # 归档中
    COMPLETED = 'completed'  # 已完成
    COMPLETED_WITH_WARNINGS = 'completed_with_warnings'  # 带警告完成
    FAILED = 'failed'  # 失败
    CANCELLED = 'cancelled'  # 已取消

