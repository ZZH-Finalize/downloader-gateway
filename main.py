import asyncio, logging, os, socket
import plugin, system_settings, log, api, dirs, history

from pathlib import Path
from argparse import ArgumentParser

def parse_args():
    parser = ArgumentParser('downloader-gateway', description='下载器网关')

    parser.add_argument('--host', dest='host', help='listen address', type=str,
                        default=system_settings.network.host)
    parser.add_argument('-p', '--port', dest='port', help='listen port', type=int,
                        required=True)
    parser.add_argument('--proxy', help='resolve and download proxy', dest='proxy',
                        type=str, default=system_settings.network.proxy)
    parser.add_argument('-v', '--verbose', dest='verbose', help='log level', type=str,
                        choices=logging.getLevelNamesMapping().keys(), default='INFO')

    return parser.parse_args()

async def main():
    args = parse_args()

    log.main.info(f'logging level: {args.verbose}')
    log.main.setLevel(args.verbose)
    log.plugin.setLevel(args.verbose)

    log.main.info(f'host: {args.host}')
    system_settings.network.host = args.host
    log.main.info(f'port: {args.port}')
    log.main.info(f'proxy: {args.proxy}')
    system_settings.network.proxy = args.proxy

    log.main.info(f'cwd: {Path('.').resolve()}')
    log.main.info(f'target: {dirs.TARGET_PATH}')
    log.main.info(f'var: {dirs.VAR_PATH}')

    log.main.info(f'plugin: {dirs.PLUGIN_PATH}')
    log.main.info(f'data: {dirs.DATA_PATH}')
    log.main.info(f'tmp: {dirs.TMP_PATH}')
    log.main.info(f'ui/dist: {dirs.UI_DIST_PATH}')
    log.main.info(f'shared: {dirs.SHARED_PATH}')
    log.main.info(f'media: {dirs.MEDIA_PATH}')

    await history.open()
    await plugin.loads()

    import uvicorn

    log.main.info(f'starting server')
    http_config = uvicorn.Config(
        api.app,
        host=system_settings.network.host,
        port=args.port,
        log_level=args.verbose
    )
    http_server = uvicorn.Server(http_config)

    # fnOS 统一网关: TRIM_APPDEST 已设置且平台支持 AF_UNIX 时,
    # 额外在 ${TRIM_APPDEST}/app.sock 提供 HTTP unix socket 监听;
    # Windows 开发机 (无 TRIM_APPDEST) 保持单 TCP 监听行为不变
    uds_path = dirs.TARGET_PATH / 'app.sock'
    unix_server = None
    coros = [http_server.serve()]
    if 'TRIM_APPDEST' in os.environ and hasattr(socket, 'AF_UNIX'):
        unix_config = uvicorn.Config(api.app, uds=str(uds_path), log_level=args.verbose)
        unix_server = uvicorn.Server(unix_config)
        # 删除残留的旧 socket 文件, 避免 bind 报 "Address already in use"
        uds_path.unlink(missing_ok=True)
        coros.append(unix_server.serve())
        log.main.info(f'uds: {uds_path}')

    try:
        await asyncio.gather(*coros)
    finally:
        if unix_server is not None:
            uds_path.unlink(missing_ok=True)
        system_settings.save()
        await history.close()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

