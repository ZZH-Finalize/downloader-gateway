<script setup lang="ts">
import { ref, shallowRef, computed, watch } from 'vue'
import { api, errMsg, type SettingPatch } from '../api'
import { fillDefaults, collectPatches, clone, type JSONSchema, type Patch } from '../schema'
import { toast } from '../toast'
import SchemaNode from './SchemaNode.vue'

const props = withDefaults(defineProps<{
  schema: JSONSchema
  value: unknown
  basePath?: string[] // PATCH 路径前缀: System 为 [], 插件为 ['plugins', id]
  omit?: string[]     // 不渲染的根属性 (System 的 plugins 由各插件页负责)
}>(), { basePath: () => [], omit: () => [] })

const emit = defineEmits<{ saved: []; reload: []; 'update:dirty': [boolean] }>()

function init(v: unknown): Record<string, unknown> {
  const filled = fillDefaults(props.schema, props.schema, clone(v) ?? {}) as Record<string, unknown>
  for (const k of props.omit) delete filled[k]
  return filled
}

const original = shallowRef<unknown>(init(props.value))
const draft = shallowRef<unknown>(init(props.value))
watch(() => props.value, v => { original.value = init(v); draft.value = init(v) })

const patches = computed<Patch[]>(() => {
  const out: Patch[] = []
  collectPatches(props.schema, props.schema, original.value, draft.value, [], out)
  return out
})
const dirty = computed(() => patches.value.length > 0)
watch(dirty, d => emit('update:dirty', d), { immediate: true })

const saving = ref(false)
async function save() {
  if (!dirty.value || saving.value) return
  saving.value = true
  try {
    // 顺序提交, 失败即停; 全部使用 set 语义 (数组整表替换)
    for (const p of patches.value) {
      const patch: SettingPatch = {
        path: [...props.basePath, ...p.path].join('/'),
        op: 'set',
        value: p.value,
      }
      await api.patchSetting(patch)
    }
    original.value = clone(draft.value)
    toast('设置已保存', 'success')
    emit('saved')
  } catch (e) {
    toast(`保存失败: ${errMsg(e)}`, 'error')
    emit('reload') // 前面的补丁可能已生效, 让父组件重新拉取服务端真实状态
  } finally {
    saving.value = false
  }
}

function reset() { draft.value = clone(original.value) }
</script>

<template>
  <div>
    <SchemaNode :schema="schema" :root="schema" :model-value="draft" :omit="omit"
      @update:model-value="draft = $event" />
    <div class="form-actions">
      <span class="muted hint">{{ dirty ? `${patches.length} 项未保存的修改` : '没有修改' }}</span>
      <span class="spacer" />
      <button class="btn" :disabled="!dirty || saving" @click="reset">重置</button>
      <button class="btn btn-primary" :disabled="!dirty || saving" @click="save">
        {{ saving ? '保存中…' : '保存' }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.form-actions {
  position: sticky;
  bottom: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 20px;
  padding: 12px 0;
  background: var(--bg);
  border-top: 1px solid var(--border);
}

.hint {
  font-size: 13px;
}
</style>
