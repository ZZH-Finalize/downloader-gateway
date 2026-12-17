import os
from pathlib import Path

PLUGIN_PATH = Path('plugins')

def get_env_path(name: str) -> list[Path] | None:
    return [Path(p) for p in os.environ.get(name, '').split(':') if p]

_data_share_paths = get_env_path('TRIM_DATA_SHARE_PATHS')
DATA_PATH = _data_share_paths[0] / 'data' if _data_share_paths else Path('data')
_tmp_path = get_env_path('TRIM_PKGTMP')
TMP_PATH = _tmp_path[0] if _tmp_path else Path('tmp')

# fnOS 安装后用户在应用设置中授权给本应用的目录通过 TRIM_DATA_ACCESSIBLE_PATHS
# 注入（冒号分隔，仅含读写/只读目录，系统最低版本 V1.1.8）。取第一个授权目录作为媒体下载根目录
_accessible_paths = get_env_path('TRIM_DATA_ACCESSIBLE_PATHS')
MEDIA_PATH = _accessible_paths[0] if _accessible_paths else Path('media')

TASK_WORKING_PATH = DATA_PATH / 'tasks'
LOG_PATH = TMP_PATH / 'log'
SETTINGS_PATH = DATA_PATH / 'settings'
SETTINGS_FILE = SETTINGS_PATH / 'settings.yaml'

PLUGIN_DATA_PATH = DATA_PATH / PLUGIN_PATH
PLUGIN_SETTINGS_PATH = SETTINGS_PATH / PLUGIN_PATH
PLUGIN_TMP_PATH = TMP_PATH / PLUGIN_PATH
PLUGIN_LOG_PATH = LOG_PATH / PLUGIN_PATH

dirs = [
    PLUGIN_PATH,

    DATA_PATH,
    TMP_PATH,

    TASK_WORKING_PATH,
    LOG_PATH,
    SETTINGS_PATH,

    PLUGIN_DATA_PATH,
    PLUGIN_SETTINGS_PATH,
    PLUGIN_TMP_PATH,
    PLUGIN_LOG_PATH,
]

for dir in dirs:
    dir.mkdir(parents=True, exist_ok=True)
