import { ref, computed } from 'vue'

// 两个页面的极简 hash 路由: '#/' 主页, '#/settings[/<id>]' 设置页
const hash = ref(window.location.hash)
window.addEventListener('hashchange', () => { hash.value = window.location.hash })

export interface Route {
    page: 'home' | 'settings'
    section: string
}

export const route = computed<Route>(() => {
    const parts = hash.value.replace(/^#\/?/, '').split('/').filter(Boolean)
    if (parts[0] === 'settings')
        return { page: 'settings', section: parts[1] ? decodeURIComponent(parts[1]) : 'system' }
    return { page: 'home', section: 'system' }
})

// 离开守卫: 设置页注册, 用于拦截"未保存就切换" (浏览器前进/后退不经过此守卫)
let leaveGuard: (() => boolean) | null = null
export function setLeaveGuard(g: (() => boolean) | null) { leaveGuard = g }

export function navigate(path: string) {
    if (leaveGuard && !leaveGuard()) return
    window.location.hash = '#/' + path
}
