import { fetchAuth } from '../auth/fetch'

// 发布闸门域 API 薄封装（纯 fetchAuth 调用，无状态；契约对齐旧壳 gate.html）
export interface GateFinding {
  rule: string
  file: string
  line: number
  snippet: string
}
export interface GateDecision {
  action: string
  note?: string
}
export interface GateBody {
  status: string
  findings: GateFinding[]
  decisions: Record<string, GateDecision>
  last_quality?: unknown
  review_md?: string
}

export async function fetchGate(taskId: string): Promise<GateBody> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/gate`)
  if (!resp.ok) throw new Error(`加载闸门失败（${resp.status}）`)
  return (await resp.json()) as GateBody
}

// 两段式重扫：硬规则同步跑完即返，agent 语境复核后台继续
export async function scanGate(taskId: string): Promise<{ ok: boolean; message: string }> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/gate/scan`, { method: 'POST' })
  const body = (await resp.json().catch(() => ({}))) as { findings?: number; detail?: string }
  return resp.ok
    ? { ok: true, message: `扫描完成：${body.findings ?? 0} 条命中，agent 语境复核后台进行中` }
    : { ok: false, message: `扫描失败：${body.detail ?? resp.status}` }
}

// 逐条裁决：fix=手动修复后重扫 / remove=删句 / waive=豁免（留证必填，前端先拦）
export type GateAction = 'fix' | 'remove' | 'waive'

export async function decideFinding(taskId: string, index: number, action: GateAction, note: string): Promise<void> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/gate/decide`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ index, action, note }),
  })
  if (!resp.ok) {
    const err = (await resp.json().catch(() => ({}))) as { detail?: string }
    throw new Error(err.detail ?? `裁决失败（${resp.status}）`)
  }
}

// 放行：course.json status=approved，解锁发布；返回 next 提示语
export async function passGate(taskId: string): Promise<string> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/gate/pass`, { method: 'POST' })
  const body = (await resp.json().catch(() => ({}))) as { next?: string; detail?: string }
  if (!resp.ok) throw new Error(body.detail ?? `放行失败（${resp.status}）`)
  return body.next ?? 'publish'
}
