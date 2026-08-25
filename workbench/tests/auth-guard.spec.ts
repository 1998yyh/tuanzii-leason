import { beforeEach, describe, expect, it } from 'vitest'
import { createRouter, createMemoryHistory, type Router } from 'vue-router'
import { installGuard, makeUnauthorizedHandler } from '../src/auth/guard'
import { clearToken, setToken } from '../src/auth/token'

// auth/guard：路由守卫三分支 + 401 跳转动作把守（等价 auth.js require/nextTarget/goLogin 语义）
const dummy = { template: '<div/>' } // 守卫测试只关心导航解析，不渲染

// 与生产 router.ts 同构的九条路由（守卫行为随路由表走，测试表必须与生产表同形）
function makeRouter(): Router {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/login', component: dummy },
      {
        path: '/',
        component: dummy,
        children: [
          { path: '', component: dummy },
          { path: 'tasks', component: dummy },
          { path: 'course/new', component: dummy },
          { path: 'settings', component: dummy },
          { path: 'process/:id', component: dummy },
          { path: 'review/:id', component: dummy },
          { path: 'gate/:id', component: dummy },
        ],
      },
      { path: '/:pathMatch(.*)*', redirect: '/' },
    ],
  })
  installGuard(router)
  return router
}

describe('auth/guard', () => {
  beforeEach(() => localStorage.clear())

  it('无 token 访问护门页 → /login 并记 next（fullPath 含 query，?task= 不丢）', async () => {
    const r = makeRouter()
    await r.push('/tasks')
    expect(r.currentRoute.value.path).toBe('/login')
    expect(r.currentRoute.value.query.next).toBe('/tasks')

    await r.push('/course/new?task=abc')
    expect(r.currentRoute.value.path).toBe('/login')
    expect(r.currentRoute.value.query.next).toBe('/course/new?task=abc')
  })

  it('无 token 访问 /login → 放行留在登录页', async () => {
    const r = makeRouter()
    await r.push('/login')
    expect(r.currentRoute.value.path).toBe('/login')
    expect(r.currentRoute.value.query.next).toBeUndefined()
  })

  it('有 token 访问护门页 → 放行', async () => {
    setToken('tok-abc')
    const r = makeRouter()
    await r.push('/tasks')
    expect(r.currentRoute.value.path).toBe('/tasks')
  })

  it('有 token 访问 /login → 按 next 回跳；无 next 回首页', async () => {
    setToken('tok-abc')
    const r = makeRouter()
    await r.push('/login?next=/tasks')
    expect(r.currentRoute.value.path).toBe('/tasks')

    await r.push('/login')
    expect(r.currentRoute.value.path).toBe('/')
  })

  it('有 token 访问 /login?next=//evil.com → safeNext 拦截回首页', async () => {
    setToken('tok-abc')
    const r = makeRouter()
    await r.push('/login?next=//evil.com')
    expect(r.currentRoute.value.path).toBe('/')
  })

  it('通配未匹配路径 → 重定向首页（有 token 时）', async () => {
    setToken('tok-abc')
    const r = makeRouter()
    await r.push('/nope/deep/path')
    expect(r.currentRoute.value.path).toBe('/')
  })

  it('unauthorized handler：跳 /login 记当前 fullPath；已在 /login 则不动作', async () => {
    setToken('tok-abc')
    const r = makeRouter()
    await r.push('/review/abc123')

    // 对齐生产时序：fetch.ts 在 401 时先 clearToken 再调 handler——
    // 否则守卫见 token 仍在，会把 /login 当「已登录回跳」弹回原页（本用例最初的翻车现场）
    clearToken()
    await makeUnauthorizedHandler(r)()
    expect(r.currentRoute.value.path).toBe('/login')
    expect(r.currentRoute.value.query.next).toBe('/review/abc123')

    // 已在登录页再触发：不再叠加 next
    await makeUnauthorizedHandler(r)()
    expect(r.currentRoute.value.path).toBe('/login')
    expect(r.currentRoute.value.query.next).toBe('/review/abc123')
  })
})
