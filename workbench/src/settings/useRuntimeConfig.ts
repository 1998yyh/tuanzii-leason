// 运行时连接配置的状态与副作用：页面只消费只读快照并调用明确动作。
import { shallowRef } from 'vue'
import {
  fetchRuntimeConfig,
  putRuntimeConfig,
  type RuntimeConfig,
  type RuntimeConfigUpdate,
} from '../api/settings'
import { errorText } from '../auth/fetch'

export interface RuntimeConfigForm {
  baseUrl: string
  model: string
  apiKey?: string
}

export function useRuntimeConfig() {
  const config = shallowRef<RuntimeConfig | null>(null)
  const loading = shallowRef(true)
  const saving = shallowRef(false)
  const error = shallowRef('')
  const message = shallowRef('')

  async function load(): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      config.value = await fetchRuntimeConfig()
    } catch (cause) {
      const text = errorText(cause)
      if (text) error.value = text
    } finally {
      loading.value = false
    }
  }

  async function save(form: RuntimeConfigForm, clearApiKey = false): Promise<void> {
    saving.value = true
    message.value = ''
    const apiKey = form.apiKey?.trim()
    const input: RuntimeConfigUpdate = {
      base_url: form.baseUrl.trim() || null,
      model: form.model.trim() || null,
    }
    if (apiKey) input.api_key = apiKey
    if (clearApiKey) input.clear_api_key = true
    try {
      config.value = await putRuntimeConfig(input)
      message.value = clearApiKey ? '已移除页面 API Key ✓' : '连接配置已保存 ✓'
    } catch (cause) {
      const text = errorText(cause)
      if (text) message.value = `失败：${text}`
    } finally {
      saving.value = false
    }
  }

  return { config, loading, saving, error, message, load, save }
}
