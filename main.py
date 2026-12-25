import asyncio, logging, dirs
import plugin, capability, system_settings, task, log, api

from argparse import ArgumentParser

def parse_args():
    parser = ArgumentParser('all-in-one-downloader', description='全能下载器')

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

    log.main.info(f'target: {dirs.TARGET_PATH}')
    log.main.info(f'var: {dirs.VAR_PATH}')

    log.main.info(f'plugin: {dirs.PLUGIN_PATH}')
    log.main.info(f'data: {dirs.DATA_PATH}')
    log.main.info(f'tmp: {dirs.TMP_PATH}')
    log.main.info(f'ui/dist: {dirs.UI_DIST_PATH}')
    log.main.info(f'media: {dirs.MEDIA_PATH}')

    await plugin.loads()

    import uvicorn

    log.main.info(f'starting server')
    config = uvicorn.Config(api.app,
                            host=system_settings.network.host,
                            port=args.port,
                            log_level=args.verbose)
    server = uvicorn.Server(config)

    try:
        await server.serve()
    finally:
        system_settings.save()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

