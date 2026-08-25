import { fetchAuth } from '../auth/fetch'

// 批次验收域 API 薄封装（纯 fetchAuth 调用，无状态；契约对齐旧壳 review.html）
export interface BatchChapter {
  num: string
  title: string
}
export interface BatchQuality {
  verdict?: string
  content_hash?: string
}
export interface BatchItem {
  batch: number
  state: string
  chapters: BatchChapter[]
  quality?: BatchQuality | null
}
export interface BatchesBody {
  status: string
  gate_mode?: string | null
  batches: BatchItem[]
  notes_tail?: string
}

export async function fetchBatches(taskId: string): Promise<BatchesBody> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/batches`)
  if (!resp.ok) throw new Error(`加载批次失败（${resp.status}）`)
  return (await resp.json()) as BatchesBody
}

// 站长拍板：approve 放行续跑 / reject 打回（评语必填，写 NOTES.md 供重做读取）
export async function actOnBatch(taskId: string, kind: 'approve' | 'reject', comment?: string): Promise<void> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/batches/${kind}`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(comment ? { comment } : {}),
  })
  if (!resp.ok) {
    const err = (await resp.json().catch(() => ({}))) as { detail?: string }
    throw new Error(err.detail ?? `操作失败（${resp.status}）`)
  }
}
