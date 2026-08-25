import { clearToken, getToken } from './token'

// HandledAuthError：401 已处理（清 token + 跳登录），页面即将卸载——调用方 catch 到直接静默
export class HandledAuthError extends Error {
  readonly handled = true as const

  constructor(message = '401：凭证失效，已跳转登录页') {
    super(message)
    this.name = 'HandledAuthError'
  }
}

// 401 已由 fetchAuth 全局处理（清 token 跳登录）——页面 catch 块的统一判官，
// 别再 instanceof HandledAuthError 满地爬（DRY：判 401 的逻辑只维护这一份）
export const isHandledAuth = (e: unknown): boolean => e instanceof HandledAuthError

// 错误文本统一出口：401 返回 null（页面静默，即将跳登录）；其余给可展示文本
export function errorText(e: unknown): string | null {
  if (e instanceof HandledAuthError) return null
  return e instanceof Error ? e.message : String(e)
}

// 401 跳登录动作（main.ts 注入 router 实现；fetch 层不直接依赖 router，保持可测）
type UnauthorizedHandler = () => void | Promise<void>
let onUnauthorized: UnauthorizedHandler | null = null

export const registerUnauthorizedHandler = (fn: UnauthorizedHandler): void => {
  onUnauthorized = fn
}

// headers 约定 plain object（auth.js 同语义：Object.assign 摊平；Headers 实例/数组形态不支持）
type FetchAuthInit = Omit<RequestInit, 'headers'> & { headers?: Record<string, string> }

// fetchAuth：auth.js fetchAuth 语义等价——自动带 Bearer；401 清 token 跳登录（调用方不再特判 401）
export async function fetchAuth(url: string, opts: FetchAuthInit = {}): Promise<Response> {
  const token = getToken()
  const headers: Record<string, string> = {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...opts.headers,
  }
  const resp = await fetch(url, { ...opts, headers })
  if (resp.status === 401) {
    clearToken()
    void onUnauthorized?.()
    throw new HandledAuthError()
  }
  return resp
}
