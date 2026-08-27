import { beforeEach, describe, expect, it, vi } from 'vitest'

const { fetchAuthMock } = vi.hoisted(() => ({ fetchAuthMock: vi.fn() }))

vi.mock('../src/auth/fetch', () => ({ fetchAuth: fetchAuthMock }))

import { fetchRuntimeConfig, putRuntimeConfig } from '../src/api/settings'

describe('运行时 Agent 连接设置请求', () => {
  beforeEach(() => {
    fetchAuthMock.mockReset()
  })

  it('读取密钥状态而不在客户端加工或保存明文', async () => {
    fetchAuthMock.mockResolvedValue(
      new Response(
        JSON.stringify({
          api_key_configured: true,
          api_key_source: 'page',
          api_key_hint: 'sk-…alue',
          base_url: 'https://compatible.example.com/anthropic',
          model: 'compatible-model',
          route_source: 'page',
        }),
      ),
    )

    await expect(fetchRuntimeConfig()).resolves.toMatchObject({
      api_key_configured: true,
      api_key_hint: 'sk-…alue',
    })
  })

  it('留空 API Key 时只提交路由更新，不把空串写成新密钥', async () => {
    fetchAuthMock.mockResolvedValue(new Response(JSON.stringify({})))

    await putRuntimeConfig({
      base_url: 'https://compatible.example.com/anthropic',
      model: 'compatible-model',
    })

    expect(fetchAuthMock).toHaveBeenCalledWith('/api/settings/runtime', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        base_url: 'https://compatible.example.com/anthropic',
        model: 'compatible-model',
      }),
    })
  })
})
