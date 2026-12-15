<template>
  <div class="home-view">
    <!-- URL 输入区 -->
    <el-card class="download-card">
      <div class="download-row">
        <el-input
          v-model="url"
          placeholder="请输入下载链接 (http/https/ftp/磁力链接)"
          size="large"
          clearable
          @keyup.enter="onSubmit"
        />
        <el-button
          type="primary"
          size="large"
          :loading="submitting"
          @click="onSubmit"
        >
          下载
        </el-button>
      </div>
    </el-card>

    <!-- 任务列表 -->
    <el-card class="task-card">
      <template #header>
        <div class="task-card-header">
          <span>任务列表</span>
          <el-button text :icon="Refresh" @click="loadTasks">刷新</el-button>
        </div>
      </template>

      <el-table :data="tasks" v-loading="loading" empty-text="暂无任务">
        <el-table-column prop="task_id" label="任务 ID" width="180" />
        <el-table-column label="状态" width="140">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="进度" min-width="200">
          <template #default="{ row }">
            <el-progress
              :percentage="Math.round((row.progress || 0) * 100)"
              :status="progressStatus(row.status)"
            />
          </template>
        </el-table-column>
        <el-table-column label="速度" width="120">
          <template #default="{ row }">
            {{ formatSpeed(row.speed) }}
          </template>
        </el-table-column>
        <el-table-column label="剩余时间" width="120">
          <template #default="{ row }">
            {{ formatEta(row.eta) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="!isFinished(row.status)"
              type="danger"
              size="small"
              plain
              @click="onCancel(row.task_id)"
            >
              取消
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { submitDownload, fetchTasks, cancelTask } from '../api'

const url = ref('')
const submitting = ref(false)
const tasks = ref([])
const loading = ref(false)

let timer = null
const POLL_INTERVAL = 2000

// 任务状态 -> 中文标签
const STATUS_LABELS = {
  created: '已创建',
  parsing: '解析中',
  downloading: '下载中',
  probing: '探测中',
  post_processing: '后处理中',
  archiving: '归档中',
  completed: '已完成',
  completed_with_warnings: '带警告完成',
  failed: '失败',
}

function statusLabel(status) {
  return STATUS_LABELS[status] || status
}

function statusTagType(status) {
  switch (status) {
    case 'completed':
      return 'success'
    case 'completed_with_warnings':
      return 'warning'
    case 'failed':
      return 'danger'
    case 'downloading':
      return 'primary'
    default:
      return 'info'
  }
}

function progressStatus(status) {
  if (status === 'failed') return 'exception'
  if (status === 'completed' || status === 'completed_with_warnings') {
    return 'success'
  }
  return undefined
}

function isFinished(status) {
  return status === 'completed' || status === 'completed_with_warnings' || status === 'failed'
}

function formatSpeed(speed) {
  if (!speed || speed <= 0) return '-'
  const units = ['B/s', 'KB/s', 'MB/s', 'GB/s']
  let i = 0
  let value = speed
  while (value >= 1024 && i < units.length - 1) {
    value /= 1024
    i++
  }
  return `${value.toFixed(2)} ${units[i]}`
}

function formatEta(eta) {
  if (!eta || eta <= 0) return '-'
  const seconds = Math.round(eta)
  if (seconds < 60) return `${seconds} 秒`
  if (seconds < 3600) return `${Math.floor(seconds / 60)} 分 ${seconds % 60} 秒`
  return `${Math.floor(seconds / 3600)} 时 ${Math.floor((seconds % 3600) / 60)} 分`
}

async function onSubmit() {
  const value = url.value.trim()
  if (!value) {
    ElMessage.warning('请输入下载链接')
    return
  }

  submitting.value = true
  try {
    const taskId = await submitDownload(value)
    ElMessage.success(`任务已提交: ${taskId}`)
    url.value = ''
    await loadTasks()
  } catch (e) {
    ElMessage.error(`提交失败: ${e.response?.data?.detail || e.message}`)
  } finally {
    submitting.value = false
  }
}

async function loadTasks() {
  loading.value = true
  try {
    tasks.value = await fetchTasks()
  } catch (e) {
    console.error('获取任务列表失败', e)
  } finally {
    loading.value = false
  }
}

async function onCancel(taskId) {
  try {
    await ElMessageBox.confirm(`确定取消任务 ${taskId} 吗?`, '提示', {
      type: 'warning',
    })
  } catch {
    return
  }

  try {
    await cancelTask(taskId)
    ElMessage.success('任务已取消')
    await loadTasks()
  } catch (e) {
    ElMessage.error(`取消失败: ${e.response?.data?.detail || e.message}`)
  }
}

onMounted(() => {
  loadTasks()
  timer = setInterval(loadTasks, POLL_INTERVAL)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped>
.download-card {
  margin-bottom: 24px;
}

.download-row {
  display: flex;
  gap: 12px;
}

.download-row .el-input {
  flex: 1;
}

.task-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
