import type { JSONSchema } from './schema'

export interface ResolveResult {
    // 如果解析器找到新的链接则填入新链接, 否则url原样填入
    url: string
    // 标题
    title: string
    // 平台
    platform: string
    // 作者
    author: string
    // 扩展名
    ext: string
    // 时长
    duration: number
}

export interface Task {
    task_id: string
    status: string
    progress: number
    speed: number
    eta: number
    metadata: ResolveResult
}

export interface SettingPatch {
    path: string
    op: 'set' | 'add' | 'del'
    value: unknown
}

export interface SettingsData {
    plugins: Record<string, Record<string, unknown>>
    [section: string]: unknown
}

export class ApiError extends Error {
    constructor(public status: number, message: string) {
        super(message)
    }
}

export function errMsg(e: unknown): string {
    return e instanceof Error ? e.message : String(e)
}

// 把 '/api/...' 解析为相对当前文档路径:
// iframe 入口下文档路径为 /app/downloader-gateway/ → /app/downloader-gateway/api/...;
// 直连 http://host:7000/ 与 vite dev 下文档路径为 / → /api/... (不变)
function resolveApiPath(path: string): string {
    const pathname = window.location.pathname
    const base = pathname.endsWith('/') ? pathname : pathname + '/'
    return base + path.replace(/^\//, '')
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
    let res: Response
    try {
        res = await fetch(resolveApiPath(path), {
            method,
            headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
            body: body !== undefined ? JSON.stringify(body) : undefined,
        })
    } catch {
        throw new ApiError(0, '网络请求失败, 请检查后端是否在运行')
    }
    if (!res.ok) {
        let detail = `${res.status} ${res.statusText}`
        try {
            const data = await res.json()
            if (typeof data?.detail === 'string') detail = data.detail
            else if (data?.detail !== undefined) detail = JSON.stringify(data.detail)
        } catch { /* 响应体非 JSON 时保留状态码信息 */ }
        throw new ApiError(res.status, detail)
    }
    const text = await res.text()
    return (text ? JSON.parse(text) : null) as T
}

export const api = {
    download: (url: string) =>
        request<{ task_id: string }>('POST', '/api/download', { url }),
    tasks: () =>
        request<Task[]>('GET', '/api/task'),
    cancelTask: (id: string) =>
        request<null>('DELETE', `/api/task/${encodeURIComponent(id)}`),
    settings: () =>
        request<SettingsData>('GET', '/api/settings'),
    patchSetting: (patch: SettingPatch) =>
        request<null>('PATCH', '/api/settings', patch),
    plugins: () =>
        request<{ plugins: string[] }>('GET', '/api/plugins'),
    schema: (pluginId?: string) =>
        request<JSONSchema>('GET',
            pluginId === undefined ? '/api/schema' : `/api/schema/${encodeURIComponent(pluginId)}`),
}
