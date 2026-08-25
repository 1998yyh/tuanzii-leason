import { fetchAuth } from '../auth/fetch'

// 任务域 API 薄封装（纯 fetchAuth 调用，无状态）
export interface TaskItem {
  id: string
  status: string
  gate_mode?: string | null
  created_at?: string | null
}

export async function fetchTasks(): Promise<TaskItem[]> {
  const resp = await fetchAuth('/api/tasks')
  if (!resp.ok) throw new Error(`加载任务列表失败（${resp.status}）`)
  return ((await resp.json()) as { tasks: TaskItem[] }).tasks
}
