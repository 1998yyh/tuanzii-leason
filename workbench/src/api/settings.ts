import { fetchAuth } from '../auth/fetch'

// Agent 设置域 API 薄封装（纯 fetchAuth 调用，无状态）
export interface PromptItem {
  name: string
  label: string
  description: string
  placeholders: string[]
  value: string
  overridden: boolean
}

export async function fetchPrompts(): Promise<PromptItem[]> {
  const resp = await fetchAuth('/api/settings/prompts')
  if (!resp.ok) throw new Error(`加载提示词失败（${resp.status}）`)
  return ((await resp.json()) as { prompts: PromptItem[] }).prompts
}

// 保存覆盖：value 传字符串；恢复默认：value 传 null（后端同端点两语义，旧壳同契约）
export async function putPrompt(name: string, value: string | null): Promise<void> {
  const resp = await fetchAuth(`/api/settings/prompts/${encodeURIComponent(name)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ value }),
  })
  if (!resp.ok) {
    const err = (await resp.json().catch(() => ({}))) as { detail?: string }
    throw new Error(err.detail ?? `保存失败（${resp.status}）`)
  }
}
