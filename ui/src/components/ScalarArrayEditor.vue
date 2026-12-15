<template>
  <div class="scalar-array-editor">
    <div v-for="(item, index) in modelValue" :key="index" class="scalar-array-row">
      <el-input
        :model-value="item"
        :disabled="disabled"
        :placeholder="placeholder"
        @update:model-value="setValue(index, $event)"
      />
      <el-button
        :disabled="disabled"
        type="danger"
        plain
        icon="Delete"
        @click="removeItem(index)"
      />
    </div>
    <el-button :disabled="disabled" plain icon="Plus" @click="addItem">
      添加
    </el-button>
  </div>
</template>

<script setup>
// vue-json-ui-editor 对标量数组(type: array + 非对象 items)会查找 "arraygroup"
// 组件渲染, 未注册时只输出一个空 div。这里提供行式编辑器。
const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  disabled: { type: Boolean, default: false },
  placeholder: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue'])

function setValue(index, value) {
  const next = [...props.modelValue]
  next[index] = value
  emit('update:modelValue', next)
}

function addItem() {
  emit('update:modelValue', [...props.modelValue, ''])
}

function removeItem(index) {
  const next = props.modelValue.filter((_, i) => i !== index)
  emit('update:modelValue', next)
}
</script>

<style scoped>
.scalar-array-editor {
  width: 100%;
}

.scalar-array-row {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
  align-items: center;
}
</style>
