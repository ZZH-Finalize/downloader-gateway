<template>
  <div class="settings-view">
    <el-card class="settings-card">
      <el-container>
        <!-- 左侧菜单: System + 插件列表 -->
        <el-aside width="200px" class="settings-aside">
          <el-menu :default-active="activeItem" @select="onSelect">
            <el-menu-item index="__system__">System</el-menu-item>
            <el-menu-item
              v-for="p in plugins"
              :key="p"
              :index="p"
            >
              {{ p }}
            </el-menu-item>
          </el-menu>
        </el-aside>

        <!-- 右侧: schema 渲染的设置表单 -->
        <el-main class="settings-main">
          <div v-loading="schemaLoading" class="settings-content">
            <template v-if="schema">
              <h3 class="settings-title">{{ activeItem === '__system__' ? 'System' : activeItem }}</h3>
              <json-editor
                v-if="model"
                ref="editorRef"
                :schema="schema"
                v-model="model"
              />
              <div class="settings-actions">
                <el-button type="primary" :loading="saving" @click="onSave">
                  保存
                </el-button>
                <el-button @click="reload">重置</el-button>
              </div>
            </template>
            <el-empty v-else-if="!schemaLoading" description="请选择左侧设置项" />
          </div>
        </el-main>
      </el-container>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  fetchPlugins,
  fetchSystemSchema,
  fetchPluginSchema,
  fetchSettings,
  modifySetting,
} from '../api'
import { dereferenceSchema } from '../utils/schema'

const SYSTEM_KEY = '__system__'

const plugins = ref([])
const activeItem = ref(SYSTEM_KEY)
const schema = ref(null)
const model = ref(null)
const schemaLoading = ref(false)
const saving = ref(false)
const editorRef = ref(null)

// 保存当前设置值的快照, 用于计算变更项
let originalSettings = null

async function loadPlugins() {
  try {
    plugins.value = await fetchPlugins()
  } catch (e) {
    console.error('获取插件列表失败', e)
  }
}

async function loadSettings() {
  try {
    originalSettings = await fetchSettings()
  } catch (e) {
    console.error('获取设置失败', e)
    originalSettings = null
  }
}

/**
 * 根据当前选中项加载 schema 与当前值
 */
async function loadCurrent() {
  const item = activeItem.value
  schemaLoading.value = true
  schema.value = null
  model.value = null

  try {
    if (item === SYSTEM_KEY) {
      schema.value = dereferenceSchema(await fetchSystemSchema())
      // 系统设置: 按 schema 顶层分组组装当前值
      const sections = Object.keys(schema.value.properties || {})
      const value = {}
      for (const section of sections) {
        value[section] = structuredClone(originalSettings?.[section] ?? {})
      }
      model.value = value
    } else {
      schema.value = dereferenceSchema(await fetchPluginSchema(item))
      // 必须深拷贝: json-editor 会原地修改传入的对象,
      // 若与 originalSettings 共享引用, 快照会被同步污染, 导致保存时检测不到变更
      model.value = structuredClone(originalSettings?.plugins?.[item] ?? {})
    }
  } catch (e) {
    ElMessage.error(`加载设置失败: ${e.response?.data?.detail || e.message}`)
  } finally {
    schemaLoading.value = false
  }
}

async function onSelect(index) {
  if (index === activeItem.value) return
  activeItem.value = index
  await loadCurrent()
}

async function reload() {
  await loadSettings()
  await loadCurrent()
}

/**
 * 递归收集对象中的叶子字段路径
 */
function collectLeaves(obj, prefix, out) {
  for (const [key, value] of Object.entries(obj || {})) {
    const path = prefix ? `${prefix}/${key}` : key
    if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
      collectLeaves(value, path, out)
    } else {
      out.push({ path, value })
    }
  }
  return out
}

function normalize(value) {
  if (value === null || value === undefined) return ''
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

/**
 * 保存: 对比快照, 仅提交发生变化的设置项
 */
async function onSave() {
  if (!model.value) return
  saving.value = true

  try {
    const isSystem = activeItem.value === SYSTEM_KEY
    const leaves = collectLeaves(model.value, '', [])
    const original = isSystem
      ? originalSettings
      : originalSettings?.plugins?.[activeItem.value]

    const tasks = leaves.map(({ path, value }) => {
      // 系统设置路径带分组前缀, 插件设置路径带 plugins/{id} 前缀
      const apiPath = isSystem
        ? path
        : `plugins/${activeItem.value}/${path}`
      return { apiPath, value }
    })

    let changed = 0
    for (const { apiPath, value } of tasks) {
      const originalValue = getOriginalValue(original, isSystem, apiPath)
      if (normalize(originalValue) === normalize(value)) continue

      await modifySetting(apiPath, 'set', value)
      changed++
    }

    if (changed === 0) {
      ElMessage.info('没有需要保存的更改')
    } else {
      ElMessage.success(`已保存 ${changed} 项设置`)
    }
    await loadSettings()
  } catch (e) {
    ElMessage.error(`保存失败: ${e.response?.data?.detail || e.message}`)
  } finally {
    saving.value = false
  }
}

/**
 * 从原始设置对象中按路径取值
 */
function getOriginalValue(original, isSystem, apiPath) {
  if (!original) return undefined
  if (isSystem) {
    return apiPath.split('/').reduce((obj, key) => obj?.[key], original)
  }
  // 插件路径: plugins/{id}/key...
  const parts = apiPath.split('/')
  return parts.slice(2).reduce((obj, key) => obj?.[key], original)
}

onMounted(async () => {
  await Promise.all([loadPlugins(), loadSettings()])
  await loadCurrent()
})
</script>

<style scoped>
.settings-card {
  min-height: 600px;
}

.settings-card .el-container {
  min-height: 560px;
}

.settings-aside {
  border-right: 1px solid #e4e7ed;
}

.settings-aside .el-menu {
  border-right: none;
}

.settings-main {
  padding: 0 24px;
}

.settings-content {
  min-height: 400px;
}

.settings-title {
  margin-top: 0;
}

.settings-actions {
  margin-top: 24px;
  display: flex;
  gap: 12px;
}

/* 隐藏 json-editor 内部渲染的 Submit 按钮所在的表单项 */
.settings-content :deep(form > .el-form-item:last-child) {
  display: none;
}

/* 对象数组(如规则列表): 每行的子字段横向排列, 删除按钮靠右 */
.settings-content :deep(.json-editor-array-row) {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 8px;
}

.settings-content :deep(.json-editor-array-row-fields) {
  flex: 1;
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 0 8px;
  min-width: 0;
}

.settings-content :deep(.json-editor-array-row-fields > .el-form-item) {
  margin-bottom: 8px;
}

/*
 * 宽度自适应规则(适用于所有对象数组行, 不针对具体设置项):
 * - 选择框/开关/数字输入等宽度可控的控件: 按内容自适应
 * - 输入框/文本域等无法预知内容宽度的控件: 占据剩余宽度
 */
.settings-content
  :deep(.json-editor-array-row-fields > .el-form-item:has(> .el-form-item__content > .el-select)) {
  flex: 0 0 auto;
}

.settings-content
  :deep(.json-editor-array-row-fields > .el-form-item:has(> .el-form-item__content > .el-select) .el-select) {
  width: auto;
}

.settings-content
  :deep(.json-editor-array-row-fields > .el-form-item:has(> .el-form-item__content > .el-switch)),
.settings-content
  :deep(.json-editor-array-row-fields > .el-form-item:has(> .el-form-item__content > .el-input-number)) {
  flex: 0 0 auto;
}

.settings-content
  :deep(.json-editor-array-row-fields > .el-form-item:has(> .el-form-item__content > .el-input)) {
  flex: 1 1 0;
  min-width: 160px;
}

.settings-content :deep(.json-editor-array-remove) {
  flex-shrink: 0;
  margin-top: 2px;
}

/* 数组标题行: 标题左、添加按钮右 */
.settings-content :deep(.json-editor-array-header) {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.settings-content :deep(.json-editor-array-title) {
  font-weight: 600;
}

/*
 * 嵌套数组(如规则内的 conditions):
 * 独占一整行, 并通过左边框 + 缩进体现其从属于上一级数组行,
 * 使渲染布局与 Settings -> rules -> conditions -> Match 的逻辑层级一致
 */
.settings-content :deep(.json-editor-array-row-fields > .json-editor-array) {
  flex: 1 1 100%;
  margin: 4px 0;
  padding: 8px 0 0 16px;
  border-left: 2px solid var(--el-border-color-light);
}

/*
 * 嵌套数组内的行(如单条匹配条件):
 * 标签自适应宽度、控件内联紧凑排列,
 * 避免继承全局 160px 标签宽度导致行过宽、与上级字段错位
 */
.settings-content :deep(.json-editor-array .json-editor-array-row-fields > .el-form-item) {
  flex: 0 0 auto;
  margin-bottom: 8px;
}

.settings-content :deep(.json-editor-array .el-form-item__label) {
  width: auto !important;
  min-width: 48px;
}

/* 嵌套行内的输入框固定宽度, 不随行拉伸(覆盖上方通用的 flex: 1 1 0 规则) */
.settings-content
  :deep(.json-editor-array .json-editor-array-row-fields > .el-form-item:has(> .el-form-item__content > .el-input)) {
  flex: 0 0 auto;
  min-width: 0;
}

.settings-content
  :deep(.json-editor-array .json-editor-array-row-fields > .el-form-item:has(> .el-form-item__content > .el-input) .el-input) {
  width: 200px;
}
</style>
