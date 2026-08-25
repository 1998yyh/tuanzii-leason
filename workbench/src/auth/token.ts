// token 读写与回跳校验——auth.js 的 token/setToken/clear/safeNext 语义等价过继
// key 固定 tuanzii_token（与旧壳一致，老登录态无缝衔接）；token 仍躺 localStorage（ADR-0001）
const KEY = 'tuanzii_token'

export const getToken = (): string => localStorage.getItem(KEY) ?? ''

export const setToken = (t: string): void => {
  localStorage.setItem(KEY, t)
}

export const clearToken = (): void => {
  localStorage.removeItem(KEY)
}

// safeNext：只收 / 开头且非 // 的站内路径（// 是协议相对外链），防开放重定向；非法一律回 '/'
export const safeNext = (raw: unknown): string => {
  const s = typeof raw === 'string' ? raw : ''
  return s.startsWith('/') && !s.startsWith('//') ? s : '/'
}
