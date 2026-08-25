<script setup lang="ts">
// 登录页：全站唯一登录入口（壳外独立页，不占骨架）
// 账号密码经 /api/auth/login 代理到 tuanzi-server-base 换 access token；成功按 next 回跳（safeNext 校验）
// dev-token 直通按钮仅 DEV_LOGIN=1 时出现（404 探测藏按钮，旧壳同语义）
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NCard, NInput } from 'naive-ui'
import { devToken, loginWithPassword } from '../api/auth'
import { safeNext, setToken } from '../auth/token'

const route = useRoute()
const router = useRouter()

const login = ref('')
const password = ref('')
const hint = ref('')
const isErr = ref(false)
const busy = ref(false)
const devOpen = ref(false)

function showHint(msg: string, err = false): void {
  hint.value = msg
  isErr.value = err
}

function jumpAfterLogin(): void {
  void router.replace(safeNext(route.query.next))
}

async function onSubmit(): Promise<void> {
  if (!login.value.trim() || !password.value) {
    showHint('用户名和密码都要填。', true)
    return
  }
  busy.value = true
  showHint('登录中…')
  try {
    setToken(await loginWithPassword(login.value.trim(), password.value))
    jumpAfterLogin()
  } catch (e) {
    showHint(e instanceof Error ? e.message : `网络错误：${e}`, true)
  } finally {
    busy.value = false
  }
}

async function onDevLogin(): Promise<void> {
  busy.value = true
  try {
    const token = await devToken()
    if (token === null) {
      showHint('直通道未开放（DEV_LOGIN 未开）。', true)
      devOpen.value = false
      return
    }
    setToken(token)
    jumpAfterLogin()
  } catch (e) {
    showHint(e instanceof Error ? e.message : `网络错误：${e}`, true)
  } finally {
    busy.value = false
  }
}

// 探测本地直通道是否开放（404 即藏按钮——旧壳同语义）
onMounted(async () => {
  try {
    devOpen.value = (await devToken()) !== null
  } catch {
    devOpen.value = false
  }
})
</script>

<template>
  <main class="login-page">
    <n-card class="card">
      <div class="brand">
        <span class="dot">团</span>
        <span>团子课堂 · 站长工作台</span>
      </div>
      <h1>登录</h1>
      <p class="sub">账号密码走 tuanzi-server-base 统一认证。</p>
      <form @submit.prevent="onSubmit">
        <n-input
          v-model:value="login"
          class="field"
          placeholder="用户名或邮箱"
          autocomplete="username"
          autofocus
        />
        <n-input
          v-model:value="password"
          class="field"
          type="password"
          placeholder="密码"
          autocomplete="current-password"
          show-password-on="click"
          @keyup.enter="onSubmit"
        />
        <n-button type="primary" attr-type="submit" :loading="busy" block>登 录</n-button>
      </form>
      <n-button v-if="devOpen" class="dev-btn" quaternary block :disabled="busy" @click="onDevLogin">
        🛠 本地开发直通（免密）
      </n-button>
      <p class="mini" :class="{ err: isErr }">{{ hint }}</p>
    </n-card>
  </main>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 20px;
  background:
    radial-gradient(circle at 12% 2%, var(--tz-page-glow), transparent 30rem),
    var(--tz-page);
}
.card {
  width: 100%;
  max-width: 400px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 600;
  margin-bottom: 22px;
}
.brand .dot {
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  background: linear-gradient(135deg, var(--tz-accent-deep), var(--tz-accent));
  color: var(--tz-page);
  font-size: 13px;
  font-weight: 700;
}
h1 {
  margin: 0 0 4px;
  font-size: 20px;
}
.sub {
  color: var(--tz-muted);
  font-size: 13px;
  margin: 0 0 20px;
}
.field {
  margin-bottom: 12px;
}
.dev-btn {
  margin-top: 10px;
}
.mini {
  font-size: 12.5px;
  color: var(--tz-muted);
  margin-top: 14px;
  min-height: 1.2em;
}
.mini.err {
  color: var(--tz-bad);
}
</style>
