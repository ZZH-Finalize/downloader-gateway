import axios from 'axios'

const http = axios.create({
  baseURL: '/api',
  timeout: 15000,
})

/**
 * 提交下载任务
 * @param {string} url 资源链接
 * @returns {Promise<string>} task_id
 */
export async function submitDownload(url) {
  const { data } = await http.post('/download', { url })
  return data.task_id
}

/**
 * 获取所有任务列表
 * @returns {Promise<Array<{task_id: string, status: string, progress: number, speed: number, eta: number}>>}
 */
export async function fetchTasks() {
  const { data } = await http.get('/task')
  return data
}

/**
 * 获取单个任务
 * @param {string} taskId
 */
export async function fetchTask(taskId) {
  const { data } = await http.get(`/task/${taskId}`)
  return data
}

/**
 * 取消任务
 * @param {string} taskId
 */
export async function cancelTask(taskId) {
  await http.delete(`/task/${taskId}`)
}

/**
 * 获取所有插件 id
 * @returns {Promise<string[]>}
 */
export async function fetchPlugins() {
  const { data } = await http.get('/plugins')
  return data.plugins
}

/**
 * 获取系统设置 schema
 */
export async function fetchSystemSchema() {
  const { data } = await http.get('/schema')
  return data
}

/**
 * 获取插件设置 schema
 * @param {string} pluginId
 */
export async function fetchPluginSchema(pluginId) {
  const { data } = await http.get(`/schema/${pluginId}`)
  return data
}

/**
 * 获取当前设置值
 */
export async function fetchSettings() {
  const { data } = await http.get('/settings')
  return data
}

/**
 * 修改单个设置项 (JSON Patch 风格)
 * @param {string} path 设置路径, 如 'network/port' 或 'plugins/yt-dlp/xxx'
 * @param {'set'|'add'|'del'} op 操作类型: 列表支持 set/add/del, 非列表仅支持 set
 * @param {*} value 设置值 (set: 新值; add: 新增表项; del: 删除下标)
 */
export async function modifySetting(path, op, value) {
  await http.patch('/settings', { path, op, value })
}

export default http
