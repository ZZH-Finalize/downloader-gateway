
import asyncio
import standard_values

from pydantic import BaseModel, Field
from typing import Callable, Literal, Annotated, TypeGuard, TypeVar
from enum import StrEnum
from pathlib import Path

from capability import *
from .plugin import Main

class CodecType(StrEnum):
    AUDIO = 'audio'
    VIDEO = 'video'
    SUBTITLE = 'subtitle'
    ATTACHMENT = 'attachment'

class Format(BaseModel):
    filename: str
    nb_streams: int
    nb_programs: int
    format_name: str
    format_long_name: str
    start_time: float
    duration: float
    size: int
    bit_rate: int
    probe_score: int
    tags: dict

class StreamBase(BaseModel):
    index: int

    codec_tag_string: str
    codec_tag: str

    disposition: dict = Field(default_factory=dict)
    tags: dict = Field(default_factory=dict)

class MediaSteream(StreamBase):
    codec_name: str
    codec_long_name: str

class AudioStream(MediaSteream):
    codec_type: Literal[CodecType.AUDIO] = CodecType.AUDIO

    channels: int
    channel_layout: str
    bits_per_sample: int
    sample_rate: int

class VideoStream(MediaSteream):
    codec_type: Literal[CodecType.VIDEO] = CodecType.VIDEO

    width: int
    height: int
    profile: str = ''

    sample_aspect_ratio: str | None = Field(default=None)
    display_aspect_ratio: str | None = Field(default=None)

class SubtitleStream(MediaSteream):
    codec_type: Literal[CodecType.SUBTITLE] = CodecType.SUBTITLE

class AttachmentStream(StreamBase):
    codec_type: Literal[CodecType.ATTACHMENT] = CodecType.ATTACHMENT

type Stream = AudioStream | VideoStream | SubtitleStream | AttachmentStream
type Streams = list[Annotated[Stream, Field(discriminator='codec_type')]]

S = TypeVar('S', bound=Stream)

def is_stream(stream_type: type[S]) -> Callable[[Stream], TypeGuard[S]]:
    def guard(stream: Stream) -> TypeGuard[S]:
        return isinstance(stream, stream_type)
    return guard

class FFProbeResult(BaseModel):
    format: Format
    streams: Streams

    @property
    def video_streams(self):
        return filter(is_stream(VideoStream), self.streams)

    @property
    def audio_streams(self):
        return filter(is_stream(AudioStream), self.streams)

    @property
    def subtitle_streams(self):
        return filter(is_stream(SubtitleStream), self.streams)

    @property
    def attachment_streams(self):
        return filter(is_stream(AttachmentStream), self.streams)

class FFProbe(ProbeCapability[Main]):
    async def run(self, media_file: Path) -> ProbeResult:
        logger = self.plugin.logger
        logger.info(f'Probing {media_file}')
        if not media_file.exists() or not media_file.is_file():
            msg = f'File not found: {media_file}'
            logger.error(msg)
            raise ProbeError(msg)

        cmds = [
            'ffprobe',
            '-v', 'error',
            '-show_format',
            '-show_streams',
            '-print_format',
            'json=compact=1',
            media_file.as_posix(),
        ]

        logger.debug(cmds)

        proc = None
        try:
            proc = await asyncio.subprocess.create_subprocess_exec(
                *cmds,
                stdout = asyncio.subprocess.PIPE,
                stderr = asyncio.subprocess.PIPE,
            )

            stdout, stderr = await proc.communicate()

            if proc.returncode != 0:
                msg = f'FFProbe failed: {stderr.decode('utf-8')}'
                logger.error(msg)
                raise ProbeError(msg)
        finally:
            if proc and proc.returncode is None:
                self.logger.info('terminate ffprobe')
                proc.terminate()
                await proc.wait()

        try:
            probe_result = FFProbeResult.model_validate_json(stdout.decode('utf-8'))
        except Exception as e:
            msg = f'Failed to parse FFProbe output: {e}'
            logger.error(msg)
            raise ProbeError(msg)

        logger.info(f'Probe Success (detailed result is printed in debug level)')
        logger.debug(probe_result)

        videos = list(probe_result.video_streams)
        audios = list(probe_result.audio_streams)
        subtitles = list(probe_result.subtitle_streams)
        attachments = list(probe_result.attachment_streams)

        ext = media_file.suffix.removeprefix('.')

        return VideoResult(
            container = standard_values.VideoContainer(ext),
            size=probe_result.format.size,
            duration=probe_result.format.duration,
            codec=videos[0].codec_name,
            resolution=(videos[0].width, videos[0].height),
            bitrate=probe_result.format.bit_rate,
            stream_num=StreamNum(
                video=len(videos),
                audio=len(audios),
                subtitle=len(subtitles),
                attachment=len(attachments),
            ),
        )
