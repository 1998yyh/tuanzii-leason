// 认证域 API 薄封装（纯 fetch 调用，无状态）
// 登录/直通是「凭证获取」——尚无 token，走裸 fetch 而非 fetchAuth（auth.js 同语义）
export async function loginWithPassword(login: string, password: string): Promise<string> {
  const resp = await fetch('/api/auth/login', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ login, password }),
  })
  if (!resp.ok) {
    const err = (await resp.json().catch(() => ({}))) as { detail?: string }
    throw new Error(err.detail ?? `登录失败（${resp.status}）`)
  }
  return ((await resp.json()) as { accessToken: string }).accessToken
}

// dev-token 直通探测/获取：404 = 直通道未开放（生产常态，返回 null 供调用方藏按钮）
export async function devToken(): Promise<string | null> {
  const resp = await fetch('/api/auth/dev-token', { method: 'POST' })
  if (resp.status === 404) return null
  if (!resp.ok) throw new Error(`dev-token 异常（${resp.status}）`)
  return ((await resp.json()) as { accessToken: string }).accessToken
}
