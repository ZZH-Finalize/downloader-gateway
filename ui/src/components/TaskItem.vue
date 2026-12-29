<script setup lang="ts">
import { computed } from 'vue'
import type { Task } from '../api'
import { formatSpeed, formatEta, toPercent, statusLabel, statusTone } from '../format'

const props = defineProps<{ task: Task }>()
const emit = defineEmits<{ cancel: [] }>()

const pct = computed(() => toPercent(props.task.progress))
const tone = computed(() => statusTone(props.task.status))
</script>

<template>
  <li class="task card">
    <div class="row">
      <span class="badge" :data-tone="tone">{{ statusLabel(task.status) }}</span>
      <span class="task-title" :title="task.metadata?.title">{{ task.metadata?.title || task.task_id }}</span>
      <span class="spacer" />
      <span class="metric">{{ formatSpeed(task.speed) }}</span>
      <span class="metric">剩余 {{ formatEta(task.eta) }}</span>
      <button class="btn-icon danger" title="取消任务" @click="emit('cancel')">✕</button>
    </div>
    <div v-if="task.metadata?.url" class="row">
      <span class="task-url mono" :title="task.metadata.url">{{ task.metadata.url }}</span>
    </div>
    <div class="row">
      <div class="bar">
        <div class="fill" :data-tone="tone" :style="{ width: pct + '%' }" />
      </div>
      <span class="pct">{{ pct }}%</span>
    </div>
  </li>
</template>

<style scoped>
.task {
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.badge {
  flex: none;
  font-size: 12px;
  padding: 2px 10px;
  border-radius: 999px;
  border: 1px solid var(--border);
  color: var(--muted);
}

.badge[data-tone='active'] {
  background: var(--accent-weak);
  border-color: transparent;
  color: var(--accent);
}

.badge[data-tone='ok'] {
  background: var(--ok-weak);
  border-color: transparent;
  color: var(--ok);
}

.badge[data-tone='err'] {
  background: var(--err-weak);
  border-color: transparent;
  color: var(--err);
}

.badge[data-tone='warn'] {
  background: var(--warn-weak);
  border-color: transparent;
  color: var(--warn);
}

.task-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
}

.task-url {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: var(--muted);
}

.metric {
  flex: none;
  font-size: 12px;
  color: var(--muted);
  white-space: nowrap;
}

.bar {
  flex: 1;
  height: 8px;
  border-radius: 999px;
  background: var(--border);
  overflow: hidden;
}

.fill {
  height: 100%;
  background: var(--accent);
  transition: width .4s;
}

.fill[data-tone='ok'] {
  background: var(--ok);
}

.fill[data-tone='err'] {
  background: var(--err);
}

.fill[data-tone='idle'] {
  background: var(--muted);
}

.pct {
  flex: none;
  width: 3.5em;
  text-align: right;
  font-size: 12px;
  color: var(--muted);
}
</style>
