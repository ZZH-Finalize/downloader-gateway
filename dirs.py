import os
from pathlib import Path

PLUGIN_DIR_NAME = 'plugins'

TARGET_PATH = Path(os.environ.get('TRIM_APPDEST', '.'))
VAR_PATH = Path(os.environ.get('TRIM_PKGVAR', '.'))

PLUGIN_PATH = TARGET_PATH / PLUGIN_DIR_NAME
DATA_PATH = VAR_PATH / 'data'
TMP_PATH = Path(os.environ.get('TRIM_PKGTMP', 'tmp'))
UI_DIST_PATH = TARGET_PATH / 'ui' / 'dist'

SHARED_PATH_TOP = Path('shares' if 'TRIM_APP_STATUS' in os.environ else '.')
SHARED_PATH = SHARED_PATH_TOP / os.environ.get('TRIM_APPNAME', '')
MEDIA_PATH = SHARED_PATH / 'media'

TASK_WORKING_PATH = TMP_PATH / 'tasks'
LOG_PATH = TMP_PATH / 'log'
SETTINGS_PATH = DATA_PATH / 'settings'
SETTINGS_FILE = SETTINGS_PATH / 'settings.yaml'

PLUGIN_DATA_PATH = DATA_PATH / PLUGIN_DIR_NAME
PLUGIN_SETTINGS_PATH = SETTINGS_PATH / PLUGIN_DIR_NAME
PLUGIN_TMP_PATH = TMP_PATH / PLUGIN_DIR_NAME
PLUGIN_LOG_PATH = LOG_PATH / PLUGIN_DIR_NAME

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
