import { fetchAuth } from '../auth/fetch'

// 任务域 API 薄封装（纯 fetchAuth 调用，无状态）
export interface TaskItem {
  id: string
  status: string
  gate_mode?: string | null
  created_at?: string | null
  retry_of?: string | null
  deleted_at?: string | null
  can_trash?: boolean
}

export async function fetchTasks(includeDeleted = false): Promise<TaskItem[]> {
  const resp = await fetchAuth(includeDeleted ? '/api/tasks?include_deleted=true' : '/api/tasks')
  if (!resp.ok) throw new Error(`加载任务列表失败（${resp.status}）`)
  return ((await resp.json()) as { tasks: TaskItem[] }).tasks
}

export interface TaskActionResult {
  task_id?: string
  action?: 'draft' | 'resume'
  status?: string
  form_url?: string
  process_url?: string
}

async function postTaskAction(taskId: string, action: 'retry' | 'trash' | 'restore'): Promise<TaskActionResult> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/${action}`, { method: 'POST' })
  if (!resp.ok) {
    const body = (await resp.json().catch(() => ({}))) as { detail?: string }
    throw new Error(body.detail ?? `${action} 失败（${resp.status}）`)
  }
  return (await resp.json()) as TaskActionResult
}

export function retryTask(taskId: string): Promise<TaskActionResult> {
  return postTaskAction(taskId, 'retry')
}

export function trashTask(taskId: string): Promise<TaskActionResult> {
  return postTaskAction(taskId, 'trash')
}

export function restoreTask(taskId: string): Promise<TaskActionResult> {
  return postTaskAction(taskId, 'restore')
}
