<script setup lang="ts">
// 应用根：Guardnet 暗黑皮肤在此灌入（darkTheme + token overrides + 中文语言包）
import { darkTheme, zhCN, dateZhCN, NConfigProvider } from 'naive-ui'
import { overrides } from './theme/overrides'
</script>

<template>
  <n-config-provider
    :theme="darkTheme"
    :theme-overrides="overrides"
    :locale="zhCN"
    :date-locale="dateZhCN"
  >
    <router-view />
  </n-config-provider>
</template>
