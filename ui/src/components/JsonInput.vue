<script setup lang="ts">
import { ref, watch } from 'vue'

// 兜底编辑器: dict / Any / 元组 / 复杂联合等无法结构化渲染的 schema.
// 失焦时解析并提交; 解析失败则保留旧值并显示错误, 不会污染草稿.
const props = defineProps<{ modelValue: unknown }>()
const emit = defineEmits<{ 'update:modelValue': [unknown] }>()

const text = ref(JSON.stringify(props.modelValue ?? null, null, 2))
const error = ref('')
const focused = ref(false)

watch(() => props.modelValue, v => {
  if (!focused.value) {
    text.value = JSON.stringify(v ?? null, null, 2)
    error.value = ''
  }
})

function onBlur() {
  focused.value = false
  try {
    emit('update:modelValue', JSON.parse(text.value))
    error.value = ''
  } catch {
    error.value = 'JSON 解析失败, 修改未应用'
  }
}
</script>

<template>
  <div class="json-input">
    <textarea v-model="text" class="input mono" rows="4" spellcheck="false" @focus="focused = true" @blur="onBlur" />
    <p v-if="error" class="error-text">{{ error }}</p>
  </div>
</template>

<style scoped>
.json-input {
  min-width: 0;
  flex: 1;
}

textarea {
  resize: vertical;
  min-height: 72px;
  font-size: 12.5px;
}

.error-text {
  margin-top: 4px;
}
</style>
