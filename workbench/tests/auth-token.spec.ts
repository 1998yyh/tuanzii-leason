import { beforeEach, describe, expect, it } from 'vitest'
import { clearToken, getToken, safeNext, setToken } from '../src/auth/token'

// auth/token：auth.js 的 token/setToken/clear/safeNext 语义等价把守
describe('auth/token', () => {
  beforeEach(() => localStorage.clear())

  it('token 读写清闭环（key 固定 tuanzii_token，与旧壳一致）', () => {
    expect(getToken()).toBe('')
    setToken('tok-abc')
    expect(getToken()).toBe('tok-abc')
    expect(localStorage.getItem('tuanzii_token')).toBe('tok-abc')
    clearToken()
    expect(getToken()).toBe('')
  })

  it('safeNext 只收 / 开头且非 // 的站内路径，非法一律回 /（防开放重定向）', () => {
    expect(safeNext('/tasks')).toBe('/tasks')
    expect(safeNext('/course/new?task=abc')).toBe('/course/new?task=abc') // query 不丢
    expect(safeNext('//evil.com')).toBe('/') // 协议相对外链
    expect(safeNext('https://evil.com')).toBe('/') // 绝对外链
    expect(safeNext('tasks')).toBe('/') // 不带斜杠
    expect(safeNext('')).toBe('/')
    expect(safeNext(undefined)).toBe('/')
    expect(safeNext(null)).toBe('/')
    expect(safeNext(42)).toBe('/') // 非字符串
    expect(safeNext(['/tasks'])).toBe('/') // vue-router query 可能是数组——拒收
  })
})
