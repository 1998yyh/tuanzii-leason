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

// 运行时连接设置：后端只下发密钥状态与掩码，api_key 从不出现在 GET 响应里。
export interface RuntimeConfig {
  api_key_configured: boolean
  api_key_source: 'page' | 'environment' | 'missing'
  api_key_hint: string | null
  base_url: string | null
  model: string | null
  route_source: 'page' | 'environment' | 'default'
}

export interface RuntimeConfigUpdate {
  base_url: string | null
  model: string | null
  api_key?: string
  clear_api_key?: boolean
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

export async function fetchRuntimeConfig(): Promise<RuntimeConfig> {
  const resp = await fetchAuth('/api/settings/runtime')
  if (!resp.ok) throw new Error(`加载连接配置失败（${resp.status}）`)
  return (await resp.json()) as RuntimeConfig
}

export async function putRuntimeConfig(input: RuntimeConfigUpdate): Promise<RuntimeConfig> {
  const body: RuntimeConfigUpdate = {
    base_url: input.base_url,
    model: input.model,
  }
  if (input.api_key) body.api_key = input.api_key
  if (input.clear_api_key) body.clear_api_key = true

  const resp = await fetchAuth('/api/settings/runtime', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!resp.ok) {
    const err = (await resp.json().catch(() => ({}))) as { detail?: string }
    throw new Error(err.detail ?? `保存连接配置失败（${resp.status}）`)
  }
  return (await resp.json()) as RuntimeConfig
}
