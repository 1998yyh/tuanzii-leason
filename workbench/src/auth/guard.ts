import type { Router } from 'vue-router'
import { getToken, safeNext } from './token'

// 路由守卫：auth.js 的 require()/nextTarget() 语义等价过继（0003 resolution 伪码定型）
// - /login：已登录按 next 回跳（缺省/非法回首页）；未登录放行
// - 护门页：无 token 记 fullPath（含 ?task= query）跳登录
export function installGuard(router: Router): void {
  router.beforeEach((to) => {
    const token = getToken()
    if (to.path === '/login') {
      return token ? safeNext(to.query.next) : true
    }
    return token ? true : { path: '/login', query: { next: to.fullPath } }
  })
}

// 401 跳登录动作（注册进 fetch 层）：记当前 fullPath 跳登录；已在登录页则不动作（防 next 叠加）
// 时序约定：fetch.ts 在 401 时先 clearToken 再调本 handler——token 若未清，守卫会把 /login 当
// 「已登录回跳」弹回原页，跳转永远落不下去
export function makeUnauthorizedHandler(router: Router): () => Promise<void> {
  return async () => {
    if (router.currentRoute.value.path === '/login') return
    await router.push({ path: '/login', query: { next: router.currentRoute.value.fullPath } })
  }
}
