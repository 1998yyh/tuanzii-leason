<script setup lang="ts">
// ConsoleShell：C2 共享骨架（0006 原型站长验收形态）——左侧页面导航纵向四菜单 + 顶栏 + 内容区
// 高亮归位：route.meta.menuKey（详情页不占一级导航，归位「任务」）
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NLayout, NLayoutContent, NLayoutHeader, NLayoutSider, NMenu } from 'naive-ui'
import type { MenuOption } from 'naive-ui'
import { clearToken } from '../auth/token'

const route = useRoute()
const router = useRouter()

const menuOptions: MenuOption[] = [
  { label: '📚 课程', key: '/' },
  { label: '📋 任务', key: '/tasks' },
  { label: '✚ 新建课程', key: '/course/new' },
  { label: '⚙️ Agent 设置', key: '/settings' },
]

// 当前菜单高亮：详情页经 meta.menuKey 归位「任务」；缺省回当前路径
const activeKey = computed(() => (route.meta.menuKey as string | undefined) ?? route.path)
const pageTitle = computed(() => (route.meta.title as string | undefined) ?? '')

function onMenuSelect(key: string): void {
  void router.push(key)
}

// 登出：清 token 回登录页（不设 next——auth.js logout 同语义）
function logout(): void {
  clearToken()
  void router.push('/login')
}
</script>

<template>
  <n-layout class="shell" has-sider>
    <n-layout-sider class="sider" :width="220" bordered>
      <div class="brand">
        <span class="dot">团</span>
        <span>站长工作台</span>
      </div>
      <n-menu
        :value="activeKey"
        :options="menuOptions"
        :indent="18"
        @update:value="onMenuSelect"
      />
    </n-layout-sider>

    <n-layout>
      <n-layout-header class="topbar" bordered>
        <span class="page-title">{{ pageTitle }}</span>
        <n-button quaternary size="small" @click="logout">登出</n-button>
      </n-layout-header>
      <n-layout-content class="content">
        <router-view />
      </n-layout-content>
    </n-layout>
  </n-layout>
</template>

<style scoped>
.shell {
  min-height: 100vh;
  background: var(--tz-page);
}
.sider {
  background: var(--tz-surface-raised);
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px 18px 14px;
  font-weight: 600;
  color: var(--tz-ink);
}
.brand .dot {
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  background: linear-gradient(135deg, var(--tz-accent-deep), var(--tz-accent));
  color: #000;
  font-size: 13px;
  font-weight: 700;
}
.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  height: 52px;
}
.page-title {
  font-weight: 600;
  color: var(--tz-muted-strong);
}
.content {
  padding: 24px;
}
</style>
