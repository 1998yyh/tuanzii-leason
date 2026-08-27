// 任务列表的读取与受保护动作：路由页只负责筛选、跳转与编排。
import { ref, shallowRef } from 'vue'
import { errorText } from '../auth/fetch'
import {
  fetchTasks,
  restoreTask,
  retryTask,
  trashTask,
  type TaskActionResult,
  type TaskItem,
} from '../api/tasks'

export function useTaskList() {
  const tasks = ref<TaskItem[]>([])
  const loading = shallowRef(false)
  const error = shallowRef('')
  const activeTaskId = shallowRef<string | null>(null)

  async function load(includeDeleted = false): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      tasks.value = (await fetchTasks(includeDeleted)).slice().reverse()
    } catch (cause) {
      error.value = errorText(cause) || '加载任务列表失败'
    } finally {
      loading.value = false
    }
  }

  async function runAction(
    taskId: string,
    action: 'retry' | 'trash' | 'restore',
  ): Promise<TaskActionResult | null> {
    activeTaskId.value = taskId
    error.value = ''
    try {
      if (action === 'retry') return await retryTask(taskId)
      if (action === 'trash') return await trashTask(taskId)
      return await restoreTask(taskId)
    } catch (cause) {
      error.value = errorText(cause) || '操作失败'
      return null
    } finally {
      activeTaskId.value = null
    }
  }

  return { tasks, loading, error, activeTaskId, load, runAction }
}
