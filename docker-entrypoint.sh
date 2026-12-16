#!/bin/sh

CMD_ARGS=""

if [ -n "$SERVER_HOST" ]; then
    CMD_ARGS="$CMD_ARGS --host $SERVER_HOST"
fi

if [ -n "$SERVER_PORT" ]; then
    CMD_ARGS="$CMD_ARGS --port $SERVER_PORT"
fi

if [ -n "$LOG_LEVEL" ]; then
    LOG_LEVEL_UPPER=$(echo "$LOG_LEVEL" | tr '[:lower:]' '[:upper:]')
    CMD_ARGS="$CMD_ARGS --verbose $LOG_LEVEL_UPPER"
fi

if [ -n "$ALL_PROXY" ]; then
    CMD_ARGS="$CMD_ARGS --proxy $ALL_PROXY"
elif [ -n "$HTTPS_PROXY" ]; then
    CMD_ARGS="$CMD_ARGS --proxy $HTTPS_PROXY"
elif [ -n "$HTTP_PROXY" ]; then
    CMD_ARGS="$CMD_ARGS --proxy $HTTP_PROXY"
fi

# PUID/PGID 模式：以 root 启动时，把 appuser 的 uid/gid 调整为宿主目录属主，
# 对齐镜像内置目录属主后降权运行；用户挂载的目录不做 chown，
# 需保证 PUID/PGID 与宿主目录属主一致（id -u / id -g 查看）
if [ "$(id -u)" = "0" ]; then
    PUID="${PUID:-1000}"
    PGID="${PGID:-1000}"

    if [ "$(id -u appuser)" != "$PUID" ]; then
        usermod -u "$PUID" appuser || { echo "usermod failed: uid $PUID may already be in use" >&2; exit 1; }
    fi
    if [ "$(id -g appuser)" != "$PGID" ]; then
        groupmod -o -g "$PGID" appuser || { echo "groupmod failed: gid $PGID may already be in use" >&2; exit 1; }
    fi

    # usermod 不会改已有文件属主，这里对齐内置目录（挂载点 chown 失败不阻断，
    # 如 CIFS 等不允许改属主的文件系统，权限由挂载参数决定）
    chown appuser:appuser /home/appuser /app/data /app/tmp /app/media 2>/dev/null || true

    exec setpriv --reuid=appuser --regid=appuser --init-groups "$@" $CMD_ARGS
fi

exec $@ $CMD_ARGS

