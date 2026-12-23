import { reactive } from 'vue'

export interface Toast {
    id: number
    kind: 'info' | 'success' | 'error'
    text: string
}

export const toasts = reactive<Toast[]>([])
let seq = 0

export function toast(text: string, kind: Toast['kind'] = 'info') {
    const item: Toast = { id: ++seq, kind, text }
    toasts.push(item)
    setTimeout(() => dismiss(item), kind === 'error' ? 6000 : 3000)
}

export function dismiss(item: Toast) {
    const i = toasts.indexOf(item)
    if (i >= 0) toasts.splice(i, 1)
}
