<script setup lang="ts">
// 连接表单仅持有浏览器内存草稿；保存事件把数据交给页面协调层，密钥不落本地存储。
import { computed, shallowRef, watch } from 'vue'
import { NButton, NCard, NInput, NPopconfirm, NTag } from 'naive-ui'
import type { RuntimeConfig } from '../../api/settings'
import type { RuntimeConfigForm } from '../../settings/useRuntimeConfig'

interface Props {
  config: RuntimeConfig
  saving: boolean
  message: string
}

const props = defineProps<Props>()
const emit = defineEmits<{
  save: [form: RuntimeConfigForm]
  clearApiKey: [form: RuntimeConfigForm]
}>()

const baseUrl = shallowRef('')
const model = shallowRef('')
const apiKey = shallowRef('')

watch(
  () => props.config,
  (config) => {
    baseUrl.value = config.base_url ?? ''
    model.value = config.model ?? ''
    apiKey.value = ''
  },
  { immediate: true },
)

const routeLabel = computed(() => {
  if (!props.config.base_url) return 'Anthropic 官方直连'
  return props.config.route_source === 'page' ? '页面兼容端点' : '服务器默认兼容端点'
})

const keyLabel = computed(() => {
  if (!props.config.api_key_configured) return '未配置 API Key'
  const source = props.config.api_key_source === 'page' ? '页面保存' : '服务器环境'
  return `API Key 已配置 · ${source}`
})

function form(): RuntimeConfigForm {
  return { baseUrl: baseUrl.value, model: model.value, apiKey: apiKey.value || undefined }
}

function submit(): void {
  emit('save', form())
}

function removePageKey(): void {
  emit('clearApiKey', form())
}
</script>

<template>
  <n-card class="runtime-card" size="small">
    <div class="runtime-head">
      <div>
        <b>Agent 连接配置</b>
        <div class="sub">保存后仅影响后续新建或续跑的任务，运行中的任务保持原配置。</div>
      </div>
      <div class="runtime-tags">
        <n-tag size="small" round bordered :type="config.api_key_configured ? 'success' : 'warning'">
          {{ keyLabel }}
        </n-tag>
        <n-tag size="small" round bordered>{{ routeLabel }}</n-tag>
      </div>
    </div>

    <div class="field">
      <span class="label">API Key</span>
      <n-input
        v-model:value="apiKey"
        type="password"
        show-password-on="click"
        placeholder="留空则保留当前 Key；新 Key 只在本次保存时提交"
        autocomplete="off"
        spellcheck="false"
      />
      <span class="mini">
        {{ config.api_key_hint ? `当前：${config.api_key_hint}` : '尚未配置；保存后将加密存储在服务器。' }}
      </span>
    </div>

    <div class="route-grid">
      <label class="field">
        <span class="label">兼容端点 BASE_URL（可选）</span>
        <n-input
          v-model:value="baseUrl"
          placeholder="https://api.example.com/anthropic"
          autocomplete="off"
          spellcheck="false"
        />
      </label>
      <label class="field">
        <span class="label">模型名（可选）</span>
        <n-input
          v-model:value="model"
          placeholder="与兼容端点对应的模型名"
          autocomplete="off"
          spellcheck="false"
        />
      </label>
    </div>
    <p class="mini route-help">兼容端点与模型名必须同时填写；二者都留空时使用 Anthropic 官方默认配置。</p>

    <div class="runtime-actions">
      <n-button type="primary" size="small" :loading="saving" @click="submit">保存连接配置</n-button>
      <n-popconfirm v-if="config.api_key_source === 'page'" @positive-click="removePageKey">
        <template #trigger>
          <n-button size="small" quaternary :disabled="saving">移除页面 API Key</n-button>
        </template>
        仅移除页面保存的 API Key；若服务器环境仍配置了 Key，会自动回退使用它。
      </n-popconfirm>
      <span class="mini hint">{{ message }}</span>
    </div>
  </n-card>
</template>

<style scoped>
.runtime-card {
  margin-bottom: 14px;
}
.runtime-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
  flex-wrap: wrap;
  margin-bottom: 14px;
}
.runtime-tags {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.sub {
  color: var(--tz-muted);
  font-size: 13px;
  margin-top: 4px;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.label {
  color: var(--tz-muted);
  font-size: 12px;
}
.mini {
  color: var(--tz-muted);
  font-size: 12px;
}
.route-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-top: 14px;
}
.route-help {
  margin: 8px 0 0;
}
.runtime-actions {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-top: 14px;
}
.hint {
  color: var(--tz-muted);
}
@media (max-width: 680px) {
  .route-grid {
    grid-template-columns: 1fr;
  }
}
</style>
