import standard_values as stv
import task, capability, log, commands
import system_settings, asyncio

from typing import Any
from pathlib import Path

type_mapping = {
    'http': stv.LinkType.HTTPS,
    'https': stv.LinkType.HTTPS,
    'magnet': stv.LinkType.MAGNET,
    'ftp': stv.LinkType.FTP
}

def identify(_task: task.Task) -> stv.LinkType:
    _task.status = task.TaskStatus.PARSING
    type = _task.url.split(':')[0]

    match type:
        case 'http' | 'https' | 'magnet' | 'ftp':
            return type_mapping[type]
        case _:
            return stv.LinkType.UNKNOWN

async def resolve(_task: task.Task) -> capability.ResolveResult:
    _task.status = task.TaskStatus.PARSING

    for plugin_name in system_settings.resolver.ids:
        cap = capability.lookup(capability.ResolveCapability, plugin_name)
        res = await cap.run(_task.url, _task.working_dir)

        if res.success:
            return res

    return capability.ResolveResult(success=False)

async def download(link_type: stv.LinkType, _task: task.Task):
    _task.status = task.TaskStatus.DOWNLOADING

    match link_type:
        case stv.LinkType.HTTPS:
            downloader_plugin = system_settings.downloader.https
        case stv.LinkType.MAGNET:
            downloader_plugin = system_settings.downloader.magnet
        case stv.LinkType.FTP:
            downloader_plugin = system_settings.downloader.ftp
        case _:
            raise capability.DownloadError(f'Unsupported link type: {link_type}')

    cap = capability.lookup(capability.DownloadCapability, downloader_plugin)

    if not cap.link_types & link_type:
        raise capability.DownloadError(f'plugin {downloader_plugin} unable to handle link type {link_type.name}')

    return await cap.run(_task.url, _task.working_dir, _task.update_progress)

async def probe(_task: task.Task) -> capability.ProbeResult:
    _task.status = task.TaskStatus.PROBING
    _task.progress = 100

    probers = capability.get_all(capability.ProbeCapability)

    for plugin_name, cap in probers.items():
        try:
            log.main.info(f'use plugin {plugin_name} probing...')
            res = await cap.run(_task.output_file)
            return res
        except Exception:
            log.main.exception(f'plugin {plugin_name} failed to probe task: {_task.id}')
            continue

    raise capability.ProbeError(f'No plugin can probe task: {_task.id}')


async def file_manager(_task: task.Task) -> Path:
    _task.status = task.TaskStatus.POST_PROCESSING
    cap = capability.lookup(capability.FileManagerCapability, system_settings.postprocess.file_manager)
    info = {'url': _task.url, 'file': str(_task.output_file)}

    if _task.info is not None:
        info.update(_task.info.model_dump(exclude={'media'}))
        media = _task.info.media.model_dump()
        resolution = media.pop('resolution', None)

        if resolution is not None:
            info.update({'width': resolution[0], 'height': resolution[1]})

        info.update(media)
    else:
        msg = f'task {_task.id} has no info'
        log.main.warning(msg)
        await _task.notify(msg)

    return await cap.run(_task.output_file, info)

async def complete(_task: task.Task):
    _task.status = task.TaskStatus.COMPLETED
    log.main.info(f'task {_task.id} completed!')
    await _task.notify(f'任务 [{_task.id}] 完成!')

def calc_size_str(size: float) -> str:
    unit = ['', 'K', 'M', 'G', 'T']
    for i in range(len(unit)):
        if size < 1024:
            return f'{size:.2f}{unit[i]}'
        size /= 1024

    return f'{size:.2f}P'

def calc_duration_str(duration: float) -> str:
    duration = int(duration)
    hours = duration // 3600
    minutes = (duration % 3600) // 60
    seconds = duration % 60

    return f'{hours:02d}:{minutes:02d}:{seconds:02d}'

async def main(_task: task.Task):
    try:
        # 根据前缀解析链接
        link_type = identify(_task)

        # 简单解析得到链接, 直接下载
        if link_type != stv.LinkType.UNKNOWN:
            download_res = await download(link_type, _task)
        # 无法判定url类型, 执行进一步解析后再下载
        else:
            # 调用插件解析链接
            result = await resolve(_task)

            # 进一步解析失败
            if not result.success:
                raise capability.ResolveError(f'Resolve failed for task: {_task.id}({_task.url})')

            _task.url = result.url
            download_res = await download(result.link_type, _task)

        _task.output_file = download_res.output_file

        # probe output file
        probe_res = await probe(_task)
        _task.record_info(download_res, probe_res)

        complete_msg = [
            f'任务 [{_task.id}] 下载完成!',
            f'平台: {download_res.platform}',
            f'作者: {download_res.author}',
            f'文件名: {_task.output_file.name}',
            f'大小: {calc_size_str(probe_res.size)}B',
            f'格式: {probe_res.container.name}',
            f'时长: {calc_duration_str(probe_res.duration)}',
            f'编码: {probe_res.codec}',
            f'流数: {probe_res.stream_num}',
        ]

        match probe_res:
            case capability.VideoResult():
                width, height = probe_res.resolution
                complete_msg.append(f'分辨率: {width}x{height}')
                complete_msg.append('码率: {:.2f}Mbps'.format(probe_res.bitrate / 1000 / 1000))
            case capability.AudioResult():
                complete_msg.append('采样率: {:.2f}Kbps'.format(probe_res.sample_rate / 1000))

        await _task.notify('\n'.join(complete_msg))

        # post process
        final_path = await file_manager(_task)
        await _task.notify(f'任务 [{_task.id}] 文件已保存至: {str(final_path.absolute())}')

        await complete(_task)
    except capability.CapabilityError as e:
        log.main.exception(f'download task failed: {_task.id}')
        await _task.notify(f'任务 [{_task.id}] 发生插件错误!\n{e}')
    except Exception as e:
        log.main.exception(f'task {_task.id} failed')
        await _task.notify(f'任务 [{_task.id}] 发生未知错误\n{e}')
    finally:
        _task.clean()
        task.remove(_task.id)

async def __notify(notify: task.NotifyCB | None, message: str):
    if notify:
        await notify(message)

async def add(url: str, notify: task.NotifyCB | None = None):
    if not url.startswith('/'):
        _task = task.add(url, notify=notify)
        _task.worker = asyncio.create_task(main(_task))

        await _task.notify(f'已添加任务 [{_task.id}]')
    else:
        command_parts = url.split(' ')
        command = command_parts[0].removeprefix('/')
        args = [] if len(command_parts) == 1 else command_parts[1:]

        try:
            if not commands.has(command):
                msg = f'命令{command}不存在'
                await __notify(notify, msg)
                log.main.warning(msg)
                return

            res = await commands.exec(command, args)
            msg = f'命令{command}执行完成'
            if res:
                msg += ': ' + res
            await __notify(notify, msg)
            log.main.info(msg)
        except Exception as e:
            msg = f'命令{command}出现异常: {e}'
            await __notify(notify, msg)
            log.main.error(msg)

