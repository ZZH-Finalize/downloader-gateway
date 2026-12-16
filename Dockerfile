# syntax=docker/dockerfile:1

########## 阶段 A: 下载 node 与 yt-dlp 独立二进制（含校验） ##########
FROM python:3.15-slim AS bins
ARG NODE_VERSION=22.24.0
ARG YTDLP_VERSION=2026.12.12
RUN python - <<'PY'
import hashlib, io, os, shutil, tarfile, urllib.request
os.makedirs("/out", exist_ok=True)
def get(u):
    with urllib.request.urlopen(u, timeout=600) as r:
        return r.read()
def sha(b): return hashlib.sha256(b).hexdigest()

# node：只取 bin/node（EJS 要求 >=22）
nv = os.environ["NODE_VERSION"]
name = f"node-v{nv}-linux-x64.tar.xz"
buf = get(f"https://nodejs.org/dist/v{nv}/{name}")
sums = get(f"https://nodejs.org/dist/v{nv}/SHASUMS256.txt").decode()
assert sha(buf) == next(l.split()[0] for l in sums.splitlines() if l.split()[-1] == name)
with tarfile.open(fileobj=io.BytesIO(buf), mode="r:xz") as tf:
    m = next(m for m in tf.getmembers() if m.name.endswith("/bin/node"))
    with tf.extractfile(m) as s, open("/out/node", "wb") as d:
        shutil.copyfileobj(s, d)
os.chmod("/out/node", 0o755)

# yt-dlp：官方独立二进制，自带 EJS 脚本与常用依赖
yv = os.environ["YTDLP_VERSION"]
base = f"https://github.com/yt-dlp/yt-dlp/releases/download/{yv}"
data = get(f"{base}/yt-dlp_linux")
sums = get(f"{base}/SHA2-256SUMS").decode()
assert sha(data) == next(l.split()[0] for l in sums.splitlines() if l.split()[-1] == "yt-dlp_linux")
open("/out/yt-dlp", "wb").write(data)
os.chmod("/out/yt-dlp", 0o755)

# CLI 全局启用 node 运行时（subprocess 调用自动生效）
open("/out/yt-dlp.conf", "w").write("--js-runtimes node\n")
PY

########## 阶段 B: 自编译最小化 ffmpeg + ffprobe ##########
FROM debian:trixie-slim AS ffmpeg
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential curl ca-certificates xz-utils pkg-config nasm zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

ENV FFMPEG_VERSION=9.1

RUN curl -fL https://ffmpeg.org/releases/ffmpeg-${FFMPEG_VERSION}.tar.xz | tar xJ -C /usr/src
WORKDIR /usr/src/ffmpeg-${FFMPEG_VERSION}
# 默认禁网络：ffmpeg 只做本地 合并/remux/抽音频/探测，http(s) 下载交给 yt-dlp 原生下载器
# 需要 ffmpeg 直接拉 https 流（直播/分段）时：去掉 --disable-network，加 --enable-openssl，
#   protocol 补 crypto,data,http,https,tcp,tls，并在上面 apt 加 libssl-dev（运行期 libssl 基础镜像已有）
RUN ./configure \
      --prefix=/opt/ffmpeg \
      --disable-everything --disable-autodetect --disable-doc --disable-ffplay \
      --disable-avdevice --disable-network \
      --disable-debug --enable-zlib --enable-iconv \
      --enable-protocol=file,pipe,concat \
      --enable-demuxer=matroska,mov,mpegts,flv,avi,aac,mp3,ogg,flac,wav,image2,image2pipe,srt,ass,webvtt,concat \
      --enable-muxer=matroska,webm,mp4,ipod,adts,mp3,ogg,opus,flac,wav,image2,image2pipe,srt,ass,webvtt,null \
      --enable-parser=aac,ac3,av1,h264,hevc,mpegaudio,opus,vorbis,vp8,vp9,flac,png,mjpeg,dca \
      --enable-decoder=aac,ac3,eac3,alac,flac,mp3,mp2,opus,vorbis,pcm_s16le,pcm_s24le,pcm_s16be,pcm_f32le,dca,mjpeg,png \
      --enable-encoder=aac,flac,alac,pcm_s16le,pcm_s24le,mjpeg,png,mov_text,subrip,ass,webvtt \
      --enable-bsf=aac_adtstoasc,h264_mp4toannexb,hevc_mp4toannexb,extract_extradata,vp9_superframe,vp9_superframe_split,mpeg4_unpack_bframes,null \
      --enable-filter=aresample,anull,null,format,aformat,scale \
    && make -j"$(nproc)" && make install \
    && strip /opt/ffmpeg/bin/ffmpeg /opt/ffmpeg/bin/ffprobe

########## 阶段 C: Python 依赖（已不含 yt-dlp） ##########
FROM python:3.15-slim AS builder
WORKDIR /build
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv \
    && UV_PROJECT_ENVIRONMENT=/opt/venv uv sync --frozen --no-dev --no-install-project
RUN find /opt/venv -depth -type d \( -name '__pycache__' -o -name 'tests' -o -name 'test' \) -exec rm -rf '{}' + \
    && find /opt/venv -type f \( -name '*.pyi' -o -name '*.pyc' \) -delete

########## 最终阶段: 纯 COPY，无任何安装 ##########
FROM python:3.15-slim

COPY --from=bins    /out/node                       /usr/local/bin/node
COPY --from=bins    /out/yt-dlp                     /usr/local/bin/yt-dlp
COPY --from=bins    /out/yt-dlp.conf                /etc/yt-dlp.conf
COPY --from=ffmpeg  /opt/ffmpeg/bin/ffmpeg          /usr/local/bin/ffmpeg
COPY --from=ffmpeg  /opt/ffmpeg/bin/ffprobe         /usr/local/bin/ffprobe
COPY --from=builder /opt/venv                       /opt/venv

WORKDIR /app
COPY main.py api.py plugin.py capability.py task.py worker.py log.py dirs.py \
     system_settings.py standard_values.py docker-entrypoint.sh ./
COPY plugins/ ./plugins/
COPY ui/dist/ ./ui/dist/
# 兜底：无论检出时行尾如何，都去掉 CR 并加执行位（sed 属 coreutils，无需安装）
RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    SERVER_HOST=0.0.0.0 \
    SERVER_PORT=7000 \
    LOG_LEVEL=info \
    ALL_PROXY= \
    HTTPS_PROXY= \
    HTTP_PROXY=

# 创建非 root 用户及写目录；PUID/PGID 模式下由 entrypoint 调整属主后降权运行
RUN useradd --create-home --shell /usr/sbin/nologin appuser \
    && mkdir -p data tmp media \
    && chown appuser:appuser data tmp media

# PUID/PGID：设为宿主目录属主的 uid/gid（宿主执行 id -u / id -g 查看），
# 保证 bind mount / named volume 的写权限；默认 1000 与 appuser 一致
ENV PUID=1000 \
    PGID=1000

# 注意：不设置 USER，容器以 root 启动，
# docker-entrypoint.sh 按 PUID/PGID 调整 appuser 的 uid/gid 后降权运行主进程

ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["python", "main.py"]

EXPOSE ${SERVER_PORT}
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${SERVER_PORT}/docs')" || exit 1
