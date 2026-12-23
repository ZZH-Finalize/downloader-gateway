<script setup lang="ts">
import { computed } from 'vue'
import {
  resolve, kindOf, isScalarKind, isCompactObject, labelFor, defaultValue,
  MAX_DEPTH, type JSONSchema,
} from '../schema'
import ScalarInput from './ScalarInput.vue'
import JsonInput from './JsonInput.vue'

// 递归渲染器: 按 schema 类型分发到 标量 / 对象 / 数组 / JSON 兜底.
// 布局完全由 schema 结构决定, 不针对任何具体设置项:
//   - 全标量对象 (如 Match)      → 行内紧凑行 / 网格
//   - 含复杂子项的对象 (如 Rule) → 纵向堆叠 / 卡片
//   - 嵌套层级用左侧细竖线表达, 而非大幅缩进
const props = withDefaults(defineProps<{
  schema: JSONSchema
  root: JSONSchema      // 根 schema, 用于解 $ref
  modelValue: unknown
  label?: string
  bare?: boolean        // 行内模式: 不渲染标签/描述包装
  hideTitle?: boolean   // 数组卡片已有标题时, 抑制子级重复标题
  depth?: number
  omit?: string[]
}>(), { label: undefined, bare: false, hideTitle: false, depth: 0, omit: () => [] })

const emit = defineEmits<{ 'update:modelValue': [unknown] }>()

const resolved = computed(() => resolve(props.schema, props.root))
// 深度封顶: 自引用模型兜底为 JSON 编辑, 防止无限递归
const kind = computed(() => (props.depth > MAX_DEPTH ? 'json' : kindOf(resolved.value)))
const isLeaf = computed(() => kind.value !== 'object' && kind.value !== 'array')
const title = computed(() => props.label ?? resolved.value.title ?? '')

// ---- 对象 ----
const entries = computed(() =>
  Object.entries(resolved.value.properties ?? {}).filter(([k]) => !props.omit.includes(k)))
const compact = computed(() => isCompactObject(resolved.value, props.root))

function childValue(key: string): unknown {
  return (props.modelValue as Record<string, unknown> | null)?.[key]
}
function setChild(key: string, v: unknown) {
  emit('update:modelValue', { ...(props.modelValue as object), [key]: v })
}

// ---- 数组 ----
const items = computed<unknown[]>(() => (Array.isArray(props.modelValue) ? props.modelValue : []))
const itemSchema = computed(() => resolved.value.items ?? {})
const itemResolved = computed(() => resolve(itemSchema.value, props.root))
const itemKind = computed(() => kindOf(itemResolved.value))
const itemTitle = computed(() => itemResolved.value.title ?? '项')
// 标量项或"全标量对象"项 → 行内; 复杂项 → 卡片
const inline = computed(() =>
  itemKind.value === 'object'
    ? isCompactObject(itemResolved.value, props.root)
    : isScalarKind(itemKind.value))

// 所有更新都走 emit 向上替换 (值语义), 不共享可变状态.
// 列表项用下标作 key 是安全的: 子组件无内部状态依赖 key (JsonInput 会 watch 外部值).
function setItem(i: number, v: unknown) {
  emit('update:modelValue', items.value.map((x, j) => (j === i ? v : x)))
}
function addItem() {
  emit('update:modelValue', [...items.value, defaultValue(itemSchema.value, props.root)])
}
function removeItem(i: number) {
  emit('update:modelValue', items.value.filter((_, j) => j !== i))
}
function moveItem(i: number, d: number) {
  const j = i + d
  if (j < 0 || j >= items.value.length) return
  const a = [...items.value]
    ;[a[i], a[j]] = [a[j], a[i]]
  emit('update:modelValue', a)
}
</script>

<template>
  <!-- 标量 / JSON 兜底 -->
  <div v-if="isLeaf" :class="bare ? 'leaf-bare' : 'field'" :title="bare ? title : undefined">
    <label v-if="!bare" class="field-label">{{ title }}</label>
    <JsonInput v-if="kind === 'json'" :model-value="modelValue"
      @update:model-value="emit('update:modelValue', $event)" />
    <ScalarInput v-else :schema="resolved" :model-value="modelValue" :placeholder="title"
      @update:model-value="emit('update:modelValue', $event)" />
    <p v-if="!bare && resolved.description" class="field-desc">{{ resolved.description }}</p>
  </div>

  <!-- 对象: bare → 行内; 全标量 → 网格; 含复杂子项 → 纵向堆叠 -->
  <section v-else-if="kind === 'object'">
    <h3 v-if="!bare && depth > 0 && !hideTitle" class="group-title">{{ title }}</h3>
    <div :class="bare ? 'obj-row' : compact ? 'obj-grid' : 'obj-stack'">
      <SchemaNode v-for="[key, sub] in entries" :key="key" :schema="sub" :root="root" :label="labelFor(key, sub)"
        :bare="bare" :model-value="childValue(key)" :depth="depth + 1" @update:model-value="setChild(key, $event)" />
    </div>
  </section>

  <!-- 数组 -->
  <section v-else class="arr">
    <h3 v-if="!bare && !hideTitle" class="group-title">
      {{ title }} <span class="count">{{ items.length }}</span>
    </h3>
    <div class="arr-items">
      <div v-for="(item, i) in items" :key="i" :class="inline ? 'arr-row' : 'card arr-card'">
        <template v-if="inline">
          <span class="row-index">{{ i + 1 }}</span>
          <SchemaNode class="arr-body" :schema="itemSchema" :root="root" :model-value="item" bare hide-title
            :depth="depth + 1" @update:model-value="setItem(i, $event)" />
          <button class="btn-icon danger" title="删除此项" @click="removeItem(i)">✕</button>
        </template>
        <template v-else>
          <div class="card-head">
            <span class="card-title">{{ itemTitle }} {{ i + 1 }}</span>
            <span class="spacer" />
            <button class="btn-icon" title="上移" :disabled="i === 0" @click="moveItem(i, -1)">↑</button>
            <button class="btn-icon" title="下移" :disabled="i === items.length - 1" @click="moveItem(i, 1)">↓</button>
            <button class="btn-icon danger" title="删除此项" @click="removeItem(i)">✕</button>
          </div>
          <SchemaNode :schema="itemSchema" :root="root" :model-value="item" hide-title :depth="depth + 1"
            @update:model-value="setItem(i, $event)" />
        </template>
      </div>
      <p v-if="items.length === 0" class="muted empty-hint">（空列表）</p>
    </div>
    <button class="btn add-btn" @click="addItem">＋ 添加{{ itemTitle }}</button>
  </section>
</template>

<style scoped>
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.field-label {
  font-size: 13px;
  font-weight: 600;
}

.field-desc {
  font-size: 12px;
  color: var(--muted);
}

.leaf-bare {
  display: flex;
  min-width: 0;
  flex: 1;
}

.group-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--muted);
  margin-bottom: 8px;
}

.count {
  font-weight: 400;
  opacity: .8;
}

.obj-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 14px 16px;
}

.obj-stack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.obj-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.obj-row>* {
  flex: 1 1 130px;
  min-width: 110px;
}

.arr-items {
  display: flex;
  flex-direction: column;
  gap: 8px;
  border-left: 2px solid var(--border);
  padding-left: 10px;
}

.arr-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.row-index {
  flex: none;
  width: 1.6em;
  text-align: right;
  font-size: 12px;
  color: var(--muted);
}

.arr-body {
  flex: 1;
  min-width: 0;
}

.arr-card {
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.card-head {
  display: flex;
  align-items: center;
  gap: 4px;
}

.card-title {
  font-size: 13px;
  font-weight: 600;
}

.empty-hint {
  font-size: 13px;
}

.add-btn {
  margin-top: 8px;
  padding: 5px 12px;
  font-size: 13px;
}
</style>
