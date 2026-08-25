import { fetchAuth } from '../auth/fetch'

// 开课草案域 API 薄封装（纯 fetchAuth 调用，无状态；契约对齐旧壳 course-form）
export interface DraftForm {
  topic: string
  gate_mode: string
  audience: string
  goals: string
  duration: string
  char_threshold: string
  deliverable: string
  publish_permission: string
  stop_conditions: string
}

export interface DraftBody {
  status: string
  mission_md?: string
  spec_md?: string
}

// 发起草案会话：返回 task_id
export async function createDraft(form: DraftForm): Promise<string> {
  const resp = await fetchAuth('/api/tasks/draft', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(form),
  })
  if (!resp.ok) throw new Error(`提交失败（${resp.status}）`)
  return ((await resp.json()) as { task_id: string }).task_id
}

// 读草案：404（任务不存在）返回 null，交调用方显式提示
export async function fetchDraft(taskId: string): Promise<DraftBody | null> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/draft`)
  if (resp.status === 404) return null
  if (!resp.ok) throw new Error(`读取草案失败（${resp.status}）`)
  return (await resp.json()) as DraftBody
}

// 保存在线编辑（MISSION/SPEC 双稿）
export async function saveDraft(taskId: string, missionMd: string, specMd: string): Promise<void> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/draft`, {
    method: 'PUT',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ mission_md: missionMd, spec_md: specMd }),
  })
  if (!resp.ok) throw new Error(`保存失败（${resp.status}）`)
}

// 锁定开跑：返回过程页路径（auto 模式锁定即点火）
export async function lockDraft(taskId: string): Promise<string> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/lock`, { method: 'POST' })
  if (!resp.ok) {
    const err = (await resp.json().catch(() => ({}))) as { detail?: string }
    throw new Error(err.detail ?? `锁定失败（${resp.status}）`)
  }
  const body = (await resp.json()) as { process_url?: string }
  return body.process_url ?? `/process/${taskId}`
}
