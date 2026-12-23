<script setup lang="ts">
import { computed } from 'vue'
import { kindOf, defaultValue, type JSONSchema } from '../schema'

// 只处理标量: enum / boolean / integer / number / string. schema 已由父组件 resolve.
const props = defineProps<{ schema: JSONSchema; modelValue: unknown; placeholder?: string }>()
const emit = defineEmits<{ 'update:modelValue': [unknown] }>()

const kind = computed(() => kindOf(props.schema))
const isNull = computed(() => props.modelValue === null || props.modelValue === undefined)
const disabled = computed(() => !!props.schema.nullable && isNull.value)
const enumIndex = computed(() => props.schema.enum?.findIndex(v => v === props.modelValue) ?? -1)
const text = computed(() => (isNull.value ? '' : String(props.modelValue)))

function onText(e: Event) { emit('update:modelValue', (e.target as HTMLInputElement).value) }
function onNumber(e: Event) {
  const v = (e.target as HTMLInputElement).value
  emit('update:modelValue', v === '' ? null : Number(v))
}
function onBool(e: Event) { emit('update:modelValue', (e.target as HTMLInputElement).checked) }
function onEnum(e: Event) {
  // 用下标映射, 兼容字符串/数字枚举
  const i = Number((e.target as HTMLSelectElement).value)
  emit('update:modelValue', props.schema.enum![i])
}
function onNullToggle(e: Event) {
  const checked = (e.target as HTMLInputElement).checked
  emit('update:modelValue', checked ? null : defaultValue(props.schema, props.schema))
}
</script>

<template>
  <div class="scalar">
    <select v-if="kind === 'enum'" class="input" :value="isNull ? '' : String(enumIndex)" :disabled="disabled"
      :title="placeholder" @change="onEnum">
      <option v-if="isNull" value="" disabled>（未设置）</option>
      <option v-for="(opt, i) in schema.enum" :key="i" :value="String(i)">{{ opt }}</option>
    </select>

    <label v-else-if="kind === 'boolean'" class="switch" :title="placeholder">
      <input type="checkbox" :checked="modelValue === true" :disabled="disabled" @change="onBool" />
      <span class="track" />
    </label>

    <input v-else-if="kind === 'integer' || kind === 'number'" class="input" type="number" :value="text"
      :step="kind === 'integer' ? 1 : 'any'" :min="schema.minimum" :max="schema.maximum" :placeholder="placeholder"
      :disabled="disabled" @input="onNumber" />

    <input v-else class="input" :type="schema.format === 'password' ? 'password' : 'text'" :value="text"
      :placeholder="placeholder" :disabled="disabled" @input="onText" />

    <label v-if="schema.nullable" class="null-toggle" title="置为 null">
      <input type="checkbox" :checked="isNull" @change="onNullToggle" /><span>null</span>
    </label>
  </div>
</template>

<style scoped>
.scalar {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.scalar>.input {
  flex: 1;
  min-width: 0;
  width: auto;
}

.switch {
  position: relative;
  display: inline-block;
  width: 38px;
  height: 22px;
  flex: none;
}

.switch input {
  position: absolute;
  inset: 0;
  opacity: 0;
  margin: 0;
  cursor: pointer;
}

.track {
  position: absolute;
  inset: 0;
  border-radius: 999px;
  background: var(--border);
  transition: background .15s;
  pointer-events: none;
}

.track::after {
  content: '';
  position: absolute;
  top: 3px;
  left: 3px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #fff;
  transition: transform .15s;
}

.switch input:checked+.track {
  background: var(--accent);
}

.switch input:checked+.track::after {
  transform: translateX(16px);
}

.switch input:disabled+.track {
  opacity: .5;
}

.null-toggle {
  flex: none;
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--muted);
  cursor: pointer;
}
</style>
