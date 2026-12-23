// 纯展示层格式化

export function formatSpeed(bytesPerSec: number): string {
    if (!Number.isFinite(bytesPerSec) || bytesPerSec <= 0) return '—'
    const units = ['B/s', 'KB/s', 'MB/s', 'GB/s', 'TB/s']
    let v = bytesPerSec, i = 0
    while (v >= 1024 && i < units.length - 1) { v /= 1024; i++ }
    return `${v >= 100 ? v.toFixed(0) : v.toFixed(1)} ${units[i]}`
}

export function formatEta(seconds: number): string {
    if (!Number.isFinite(seconds) || seconds < 0) return '—'
    const t = Math.round(seconds)
    const pad = (n: number) => String(n).padStart(2, '0')
    const h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), s = t % 60
    return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`
}

// 约定后端 progress 为 0~1 的小数; 若后端实际是 0~100, 只需改这一个函数
export function toPercent(progress: number): number {
    //   const p = Number.isFinite(progress) ? progress : 0
    //   return Math.round(Math.min(1, Math.max(0, p)) * 100)
    return progress
}

const STATUS_LABELS: Record<string, string> = {
    pending: '等待中', queued: '排队中', waiting: '等待中',
    downloading: '下载中', running: '进行中', active: '下载中',
    paused: '已暂停',
    finished: '已完成', completed: '已完成', done: '已完成', success: '已完成',
    error: '出错', failed: '失败',
    cancelled: '已取消', canceled: '已取消',
}
export function statusLabel(status: string): string {
    return STATUS_LABELS[status] ?? status
}

type Tone = 'active' | 'ok' | 'err' | 'warn' | 'idle'
const STATUS_TONES: Record<string, Tone> = {
    downloading: 'active', running: 'active', active: 'active',
    pending: 'warn', queued: 'warn', waiting: 'warn',
    finished: 'ok', completed: 'ok', done: 'ok', success: 'ok',
    error: 'err', failed: 'err',
}
export function statusTone(status: string): Tone {
    return STATUS_TONES[status] ?? 'idle'
}
