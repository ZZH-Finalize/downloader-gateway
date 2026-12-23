<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { api, errMsg, type Task } from '../api'
import { toast } from '../toast'
import TaskItem from '../components/TaskItem.vue'

const POLL_MS = 2000

const url = ref('')
const submitting = ref(false)
const tasks = ref<Task[]>([])
const listError = ref('')
let timer: number | undefined
let inFlight = false

async function refresh() {
  if (inFlight) return
  inFlight = true
  try {
    tasks.value = await api.tasks()
    listError.value = ''
  } catch (e) {
    listError.value = errMsg(e)
  } finally {
    inFlight = false
  }
}

async function submit() {
  const u = url.value.trim()
  if (!u || submitting.value) return
  submitting.value = true
  try {
    await api.download(u)
    url.value = ''
    toast('已提交下载任务', 'success')
    refresh()
  } catch (e) {
    toast(`提交失败: ${errMsg(e)}`, 'error')
  } finally {
    submitting.value = false
  }
}

async function cancel(id: string) {
  try {
    await api.cancelTask(id)
    toast(`已取消任务 ${id}`)
  } catch (e) {
    toast(`取消失败: ${errMsg(e)}`, 'error')
  }
  refresh()
}

function onVisibility() { if (!document.hidden) refresh() }

onMounted(() => {
  refresh()
  // 页面不可见时暂停轮询, 回到前台立即刷新一次
  timer = window.setInterval(() => { if (!document.hidden) refresh() }, POLL_MS)
  document.addEventListener('visibilitychange', onVisibility)
})
onUnmounted(() => {
  window.clearInterval(timer)
  document.removeEventListener('visibilitychange', onVisibility)
})
</script>

<template>
  <div>
    <form class="url-form" @submit.prevent="submit">
      <input v-model="url" class="input" type="text" placeholder="输入要下载的 URL, 回车或点击按钮提交" />
      <button class="btn btn-primary" type="submit" :disabled="submitting || !url.trim()">
        {{ submitting ? '提交中…' : '下载' }}
      </button>
    </form>

    <div class="task-head">
      <h2>任务列表</h2>
      <span class="muted">{{ tasks.length }} 个任务 · 每 {{ POLL_MS / 1000 }} 秒自动刷新</span>
      <span class="spacer" />
      <button class="btn" @click="refresh">刷新</button>
    </div>

    <p v-if="listError" class="error-text">任务列表刷新失败: {{ listError }}</p>
    <ul v-if="tasks.length" class="task-list">
      <TaskItem v-for="t in tasks" :key="t.task_id" :task="t" @cancel="cancel(t.task_id)" />
    </ul>
    <p v-else class="muted empty">暂无任务</p>
  </div>
</template>

<style scoped>
.url-form {
  display: flex;
  gap: 10px;
}

.url-form .input {
  flex: 1;
}

.url-form .btn {
  flex: none;
  min-width: 88px;
}

.task-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 20px 0 10px;
}

.task-head h2 {
  font-size: 16px;
}

.task-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.empty {
  padding: 24px 0;
  text-align: center;
}
</style>
