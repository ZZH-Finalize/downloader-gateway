<script setup lang="ts">
import { ref, shallowRef, computed, watch, onMounted, onUnmounted } from 'vue'
import { api, errMsg, type SettingsData } from '../api'
import { route, navigate, setLeaveGuard } from '../router'
import { toast } from '../toast'
import type { JSONSchema } from '../schema'
import SchemaForm from '../components/SchemaForm.vue'

const SYSTEM = 'system' // 保留 id, 约定插件不使用此名

const plugins = ref<string[]>([])
const settings = shallowRef<SettingsData | null>(null)
const loadError = ref('')
const schema = shallowRef<JSONSchema | null>(null)
const schemaError = ref('')
const formDirty = ref(false)
const schemaCache = new Map<string, JSONSchema>()

const section = computed(() => route.value.section)
const isSystem = computed(() => section.value === SYSTEM)
const navItems = computed(() => [SYSTEM, ...plugins.value])

const value = computed(() => {
  if (!settings.value) return null
  // System: 整个 settings 对象, 根 schema 的属性会各取所需
  // 插件:   plugins[<id>], 缺失时用空对象 (由 schema 默认值补齐)
  return isSystem.value ? settings.value : settings.value.plugins[section.value] ?? {}
})

async function loadBase() {
  loadError.value = ''
  try {
    const [p, s] = await Promise.all([api.plugins(), api.settings()])
    plugins.value = p.plugins
    settings.value = s
  } catch (e) {
    loadError.value = errMsg(e)
  }
}

watch([section, settings], async ([id]) => {
  schemaError.value = ''
  schema.value = schemaCache.get(id) ?? null
  if (!settings.value || schema.value) return
  try {
    const s = await api.schema(id === SYSTEM ? undefined : id)
    schemaCache.set(id, s)
    if (section.value === id) schema.value = s // 防止快速切换时的竞态
  } catch (e) {
    if (section.value === id) schemaError.value = errMsg(e)
  }
}, { immediate: true })

function select(id: string) {
  if (id !== section.value) navigate(`settings/${encodeURIComponent(id)}`)
}

async function reload() {
  try { settings.value = await api.settings() }
  catch (e) { toast(errMsg(e), 'error') }
}

onMounted(() => {
  // 切换插件或离开设置页前拦截未保存修改 (浏览器前进/后退不经过此守卫)
  setLeaveGuard(() => !formDirty.value || window.confirm('有未保存的设置修改, 确定离开吗?'))
  loadBase()
})
onUnmounted(() => setLeaveGuard(null))
</script>

<template>
  <div class="settings-page">
    <aside class="sidebar">
      <h2 class="side-title">设置</h2>
      <template v-if="loadError">
        <p class="error-text">{{ loadError }}</p>
        <button class="btn retry" @click="loadBase">重试</button>
      </template>
      <ul v-else class="nav-list">
        <li v-for="id in navItems" :key="id">
          <button class="nav-item" :class="{ active: id === section }" @click="select(id)">
            {{ id === SYSTEM ? 'System' : id }}
          </button>
        </li>
      </ul>
    </aside>

    <main class="settings-main">
      <h1 class="page-title">{{ isSystem ? 'System' : section }}</h1>
      <p v-if="!settings" class="muted">{{ loadError ? '加载失败, 请在左侧重试' : '加载中…' }}</p>
      <p v-else-if="schemaError" class="error-text">Schema 加载失败: {{ schemaError }}</p>
      <p v-else-if="!schema" class="muted">加载中…</p>
      <SchemaForm v-else :key="section" :schema="schema" :value="value"
        :base-path="isSystem ? [] : ['plugins', section]" :omit="isSystem ? ['plugins'] : []" v-model:dirty="formDirty"
        @saved="reload" @reload="reload" />
    </main>
  </div>
</template>

<style scoped>
.settings-page {
  display: grid;
  grid-template-columns: 190px minmax(0, 1fr);
  gap: 28px;
  align-items: start;
}

.sidebar {
  position: sticky;
  top: 70px;
}

.side-title {
  font-size: 13px;
  color: var(--muted);
  margin-bottom: 8px;
  letter-spacing: .05em;
}

.retry {
  margin-top: 8px;
}

.nav-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.nav-item {
  width: 100%;
  text-align: left;
  padding: 8px 12px;
  border: none;
  border-radius: 8px;
  background: none;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-item:hover {
  background: var(--panel);
}

.nav-item.active {
  background: var(--accent-weak);
  color: var(--accent);
  font-weight: 600;
}

.page-title {
  font-size: 18px;
  margin-bottom: 16px;
}

@media (max-width: 720px) {
  .settings-page {
    grid-template-columns: 1fr;
  }

  .sidebar {
    position: static;
  }

  .nav-list {
    flex-direction: row;
    flex-wrap: wrap;
  }

  .nav-item {
    width: auto;
  }
}
</style>
