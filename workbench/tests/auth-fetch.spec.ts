import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fetchAuth, HandledAuthError, registerUnauthorizedHandler } from '../src/auth/fetch'
import { getToken, setToken } from '../src/auth/token'

// auth/fetch：auth.js fetchAuth 语义等价把守——Bearer 注入 / 401 handled / 非 401 不跳
function fakeResponse(status: number, body = '{}'): Response {
  return new Response(body, { status })
}

describe('auth/fetch', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
    registerUnauthorizedHandler(() => {}) // 模块级 handler 复位，防串测
  })

  it('有 token 自动带 Bearer 头；调用方自定义头合并不丢', async () => {
    setToken('tok-abc')
    const spy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(fakeResponse(200))
    await fetchAuth('/api/tasks', { headers: { 'x-custom': '1' } })
    const headers = spy.mock.calls[0][1]?.headers as Record<string, string>
    expect(headers.Authorization).toBe('Bearer tok-abc')
    expect(headers['x-custom']).toBe('1')
  })

  it('无 token 不带 Authorization', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(fakeResponse(200))
    await fetchAuth('/api/tasks')
    const headers = spy.mock.calls[0][1]?.headers as Record<string, string>
    expect(headers.Authorization).toBeUndefined()
  })

  it('401：清 token + 触发 unauthorized 回调 + 抛 HandledAuthError（handled 标记）', async () => {
    setToken('tok-expired')
    const handler = vi.fn()
    registerUnauthorizedHandler(handler)
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(fakeResponse(401))

    const err = await fetchAuth('/api/tasks').catch((e: unknown) => e)
    expect(err).toBeInstanceOf(HandledAuthError)
    expect((err as HandledAuthError).handled).toBe(true)
    expect(getToken()).toBe('')
    expect(handler).toHaveBeenCalledTimes(1)
  })

  it('非 401 错误码（500）原样返回：不跳登录、不抛、token 不动', async () => {
    setToken('tok-abc')
    const handler = vi.fn()
    registerUnauthorizedHandler(handler)
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(fakeResponse(500))

    const resp = await fetchAuth('/api/tasks')
    expect(resp.status).toBe(500)
    expect(getToken()).toBe('tok-abc')
    expect(handler).not.toHaveBeenCalled()
  })
})
