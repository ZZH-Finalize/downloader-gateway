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

exec $@ $CMD_ARGS

