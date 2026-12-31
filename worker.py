import standard_values as stv
import task, capability, log, commands, history
import system_settings, asyncio, shutil

from typing import Any
from pathlib import Path
from datetime import datetime

type_mapping = {
    'http': stv.LinkType.HTTPS,
    'https': stv.LinkType.HTTPS,
    'magnet': stv.LinkType.MAGNET,
    'ftp': stv.LinkType.FTP
}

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

    cap = capability.lookup(capability.ResolveCapability, system_settings.resolver.id)
    return await cap.run(_task.url, _task.working_dir)

async def do_download(link_type: stv.LinkType, _task: task.Task) -> capability.DownloadResult:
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

    if _task.resolved_info is None:
        raise capability.DownloadError(f'task [{_task.id}] has no resolved info')

    _task.target_dir.mkdir(exist_ok=True)

    return await cap.run(_task.resolved_info, _task.target_dir, _task.update_progress)

async def probe(_task: task.Task) -> capability.ProbeResult:
    assert _task.download_info is not None

    _task.status = task.TaskStatus.PROBING
    _task.progress = 100

    probers = capability.get_all(capability.ProbeCapability)

    for plugin_name, cap in probers.items():
        try:
            log.main.info(f'use plugin {plugin_name} probing...')
            res = await cap.run(_task.download_info.output_file)
            return res
        except Exception:
            log.main.exception(f'plugin {plugin_name} failed to probe task: {_task.id}')
            continue

    raise capability.ProbeError(f'No plugin can probe task: {_task.id}')

async def file_manager(_task: task.Task) -> Path:
    assert _task.resolved_info is not None

    _task.status = task.TaskStatus.PARSING
    cap = capability.lookup(capability.FileManagerCapability, system_settings.postprocess.file_manager)

    return await cap.run(_task.resolved_info)

async def complete(_task: task.Task):
    assert _task.resolved_info is not None
    assert _task.download_info is not None
    assert _task.media_info is not None

    _task.status = task.TaskStatus.COMPLETED

    task_key = _task.hash()

    if not await history.exists(task_key):
        await history.put(task_key, history.DownloadHistory(
            url=_task.resolved_info.url,
            file_path=_task.download_info.output_file,
            created_at=_task.created_at,
            finished_at=datetime.now()
        ))

    complete_msg = [
        '完成!',
        f'平台: {_task.resolved_info.platform}',
        f'作者: {_task.resolved_info.author}',
        f'文件名: {_task.download_info.output_file.name}',
        f'大小: {calc_size_str(_task.media_info.size)}B',
        f'格式: {_task.media_info.container.name}',
        f'时长: {calc_duration_str(_task.media_info.duration)}',
        f'编码: {_task.media_info.codec}',
        f'流数: {_task.media_info.stream_num}',
    ]

    match _task.media_info:
        case capability.VideoResult():
            width, height = _task.media_info.resolution
            complete_msg.append(f'分辨率: {width}x{height}')
            complete_msg.append('码率: {:.2f}Mbps'.format(_task.media_info.bitrate / 1000 / 1000))
        case capability.AudioResult():
            complete_msg.append('采样率: {:.2f}Kbps'.format(_task.media_info.sample_rate / 1000))\

    await _task.notify('\n'.join(complete_msg))

def remove_cwd(_task: task.Task):
    shutil.rmtree(_task.working_dir, ignore_errors=True)

def clean(_task: task.Task):
    _task.cancel()

    if _task.status == task.TaskStatus.COMPLETED:
        remove_cwd(_task)
    elif not system_settings.generic.keep_files_when_failed:
        remove_cwd(_task)

async def download(link_type: stv.LinkType, _task: task.Task) -> capability.DownloadResult:
    # fetch history info
    task_key = _task.hash()
    history_info = await history.get(task_key)

    message = ''

    # 历史信息存在
    if history_info is not None:
        log.main.debug('history info exist')
        # 历史信息中的路径存在
        if history_info.file_path.exists():
            log.main.debug(f'history file exist: {history_info.file_path}')
            messages = [
                '曾经下载过',
                f'创建时间: {history_info.created_at}',
                f'完成时间: {history_info.finished_at}',
                f'url: {history_info.url}',
                f'文件位于: {history_info.file_path.resolve()}',
            ]

            await _task.notify('\n'.join(messages))
            # 跳过下载直接返回
            return capability.DownloadResult(output_file=history_info.file_path)
        # 历史信息中的路径不存在
        else:
            # 当前规则匹配到的文件存在, 说明用户自行移动了文件, 可能还更新了规则
            target_path = _task.target_dir / history_info.file_path.name
            if target_path.exists():
                log.main.debug(f'history file not exist, but {target_path} is exist')
                # 更新历史信息里的路径
                history_info.file_path = target_path
                await history.put(task_key, history_info)
                await _task.notify(f'曾经下载过, 但文件在当前规则路径下找到(与记录不符), 已更新记录')
                return capability.DownloadResult(output_file=target_path)
            else:
                log.main.debug(f'history file not exist and {target_path} is not exist')
                message += '曾经下载过, 但文件已丢失\n'
                # 删除历史信息, 本次下载相当于一次全新下载
                await history.delete(task_key)
    # 历史信息不存在
    else:
        assert _task.resolved_info is not None
        log.main.debug(f'history info does not exist, try to glob: {_task.target_dir}')
        target_path = None
        from annotationlib import Format
        from typing import get_args

        search_exts: list[str] = []

        for e in get_args(stv.Container.evaluate_value(Format.VALUE)):
            for c in e:
                search_exts.append(c.value)

        for ext in search_exts:
            try:
                target_path = next(_task.target_dir.glob(f'*.{ext}'))
                break
            except Exception as e:
                log.main.exception(f'glob fail: {ext}')

        if target_path is not None and target_path.exists():
            # 返回下载输出文件路径, complete的时候就会进入数据库
            await _task.notify(f'没有历史记录, 但文件已经存在, 本次跳过下载并新增历史记录')
            return capability.DownloadResult(output_file=target_path)
        else:
            log.main.debug('target path not exist')

    message += f'文件将保存在: {_task.target_dir}'
    await _task.notify(message)
    return await do_download(link_type, _task)

async def main(_task: task.Task):
    try:
        # 根据前缀解析链接
        link_type = identify(_task)

        if link_type == stv.LinkType.UNKNOWN:
            raise capability.ResolveError(f'task url: {_task.url} unable to identify url type')

        # resolve metadata
        _task.resolved_info = await resolve(_task)
        # find final path
        _task.target_dir = await file_manager(_task)
        # download
        _task.download_info = await download(link_type, _task)
        # probe output file
        _task.media_info = await probe(_task)
        # task complete
        await complete(_task)
    except capability.CapabilityError as e:
        await _task.notify(f'发生插件错误!\n{e}')
    except Exception as e:
        await _task.notify(f'发生错误\n{e}')
    finally:
        clean(_task)
        task.remove(_task.id)

async def __notify(notify: task.NotifyCB | None, message: str):
    if notify:
        await notify(message)

async def add(url: str, notify: task.NotifyCB | None = None):
    if not url.startswith('/'):
        _task = task.add(url, notify=notify)
        _task.worker = asyncio.create_task(main(_task))

        await _task.notify(f'已添加')
    else:
        command_parts = url.split(' ')
        command = command_parts[0].removeprefix('/')
        args = [] if len(command_parts) == 1 else command_parts[1:]

        try:
            if not commands.has(command):
                await __notify(notify, f'命令{command}不存在')
                return

            res = await commands.exec(command, args)
            msg = f'命令{command}执行完成'
            if res:
                msg += ': ' + res
            await __notify(notify, msg)
        except Exception as e:
            await __notify(notify, f'命令{command}出现异常: {e}')

