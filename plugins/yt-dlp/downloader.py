import asyncio, shutil
import standard_values as stv
import log, system_settings

from pathlib import Path
from capability import *
from .common import *

def conv_float_safe(v: str) -> float | None:
    try:
        return float(v)
    except ValueError:
        return None

async def pump(logger: log.Logger, stream: asyncio.StreamReader, progress_cb: PROGRESS_CB):
    final_filepath = ''

    while True:
        line = await stream.readline()
        line = line.decode(encoding='utf-8', errors='ignore').strip()
        if not line:
            break

        if line.startswith('progress:'):
            logger.debug(line)
            line = line.removeprefix('progress:')
            progress_part = line.split('|')
            if len(progress_part) == 3:
                percent = conv_float_safe(progress_part[0].removesuffix('%'))
                speed = conv_float_safe(progress_part[1])
                eta = conv_float_safe(progress_part[2])

                progress_cb(percent, speed, eta)
        elif line.startswith('__final_file__:'):
            logger.debug(line)
            final_filepath = line.removeprefix('__final_file__:')
        else:
            logger.info(line)

    return final_filepath

class Downloader(DownloadCapability[PluginMain]):
    link_types: stv.LinkType = stv.LinkType.HTTPS

    async def exec_and_collect(self, proc: asyncio.subprocess.Process, progress_cb: PROGRESS_CB):
        if proc.stdout is None:
            self.logger.error('process has no stdout')
            raise DownloadError(f'yt-dlp process error (no stdout)')

        async with asyncio.TaskGroup() as tg:
            stdout_task = tg.create_task(pump(self.logger, proc.stdout, progress_cb))
            stderr_task = tg.create_task(drain(proc.stderr))

            await proc.wait()

        final_filepath, err_msg = stdout_task.result(), stderr_task.result()

        return proc.returncode, Path(final_filepath), err_msg

    async def run(self, info: ResolveResult, working_dir: Path, progress_cb: PROGRESS_CB) -> DownloadResult:
        settings = self.plugin.settings

        flags = [
            '-o', '%(title)s.%(ext)s',
            '--js-runtimes', settings.js_runtime.value,
            '--color', 'never',

            '--retries', str(settings.retries),

            '--progress',
            '--newline',
            '--encoding', 'utf-8',
            '--progress-template', 'download:progress:%(progress._percent_str)s|%(progress.speed)s|%(progress.eta)s',
            '--print', 'after_move:__final_file__:%(filepath)s',

            '--sub-format', settings.subtitle_formats,
            '--sub-langs', settings.subtitle_langs,
            '--audio-format', settings.audio_format,
        ]

        if info.platform != 'twitter':
            flags.extend(['-t', settings.container])

        info_file_path = None
        try:
            task_tmp_path = self.plugin.tmp_path / calc_url_hash(info.url)
            info_file_path = next(task_tmp_path.glob('*.json'))
            flags.extend(['--load-info-json', str(info_file_path.resolve())])
            self.logger.info(f'reuse metadata file: {info_file_path}')
        except Exception as e:
            self.logger.warning(f'reuse metadata file failed\n{e}')

        # 添加所有平台的flags
        flags.extend(settings.platform_flags.all.downloader)

        # 添加特定平台的flags
        platform_flags: list[str] | None = getattr(settings.platform_flags, info.platform)
        if platform_flags is not None:
            flags.extend(platform_flags)

        proc = None
        try:
            proc = await self.plugin.run_process(info.url, working_dir, flags)
            returncode, final_filepath, err_msg = await self.exec_and_collect(proc, progress_cb)

            if returncode != 0:
                if err_msg is not None:
                    raise DownloadError(err_msg)
                raise DownloadError('Failed to download (no stderr msg)')
        finally:
            if proc and proc.returncode is None:
                self.logger.info('terminate yt-dlp')
                proc.terminate()
                await proc.wait()

            if info_file_path is not None:
                self.logger.debug(f'clean metadata dir: {info_file_path.parent}')
                shutil.rmtree(info_file_path.parent, ignore_errors=True)

        # 确保最终文件路径正确
        if not final_filepath.exists():
            self.logger.info(f'yt-dlp output file {final_filepath} does not exist, try to glob file')
            try:
                final_filepath = next(working_dir.glob(f'*{final_filepath.suffix}'))
            except:
                raise DownloadError(f'final filepath not exist: {final_filepath} and glob failed')

        return DownloadResult(
            output_file=final_filepath,
        )
