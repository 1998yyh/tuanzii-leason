import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import { registerUnauthorizedHandler } from './auth/fetch'
import { makeUnauthorizedHandler } from './auth/guard'
import { injectCssVars } from './theme/css-vars'

injectCssVars() // :root CSS 变量先行，首帧就不裸奔
registerUnauthorizedHandler(makeUnauthorizedHandler(router)) // 401 跳登录动作装配进 fetch 层
createApp(App).use(router).mount('#app')
