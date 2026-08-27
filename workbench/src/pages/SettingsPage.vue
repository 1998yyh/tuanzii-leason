<script setup lang="ts">
// ⚙️ Agent 设置页：生产提示词查看 / 覆盖保存 / 恢复默认（旧壳 home 设置 tab 语义对齐）
// 契约：PUT /api/settings/prompts/{name} {value}；value=null 即恢复默认（同端点两语义）
import { onMounted, ref } from 'vue'
import { NButton, NCard, NInput, NPopconfirm, NTag } from 'naive-ui'
import RuntimeConfigCard from '../components/settings/RuntimeConfigCard.vue'
import { fetchPrompts, putPrompt, type PromptItem } from '../api/settings'
import { errorText } from '../auth/fetch'
import { useRuntimeConfig } from '../settings/useRuntimeConfig'

const prompts = ref<PromptItem[]>([])
// 编辑缓冲：name → 当前文本（与 cards 解耦，保存失败不丢输入）
const drafts = ref<Record<string, string>>({})
const hints = ref<Record<string, string>>({})
const loading = ref(true)
const error = ref('')
const runtime = useRuntimeConfig()

onMounted(() => {
  void loadPrompts()
  void runtime.load()
})

async function loadPrompts(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const list = await fetchPrompts()
    prompts.value = list
    for (const p of list) drafts.value[p.name] = p.value
  } catch (e) {
    const msg = errorText(e)
    if (msg) error.value = msg
  } finally {
    loading.value = false
  }
}

async function save(name: string): Promise<void> {
  hints.value[name] = ''
  try {
    await putPrompt(name, drafts.value[name] ?? '')
    await loadPrompts()
    hints.value[name] = '已保存 ✓'
  } catch (e) {
    const msg = errorText(e)
    if (msg) hints.value[name] = `失败：${msg}`
  }
}

async function reset(name: string): Promise<void> {
  hints.value[name] = ''
  try {
    await putPrompt(name, null)
    await loadPrompts()
    hints.value[name] = '已恢复默认 ✓'
  } catch (e) {
    const msg = errorText(e)
    if (msg) hints.value[name] = `失败：${msg}`
  }
}
</script>

<template>
  <div class="settings-page">
    <RuntimeConfigCard
      v-if="runtime.config.value"
      :config="runtime.config.value"
      :saving="runtime.saving.value"
      :message="runtime.message.value"
      @save="runtime.save"
      @clear-api-key="(form) => runtime.save(form, true)"
    />
    <n-card v-else class="runtime-card" size="small">
      <div v-if="runtime.loading.value" class="empty">加载连接配置…</div>
      <div v-else class="empty">{{ runtime.error.value || '连接配置暂不可用。' }}</div>
    </n-card>
    <p class="tip">
      改的是 agent 生产提示词，保存即刻生效（下次会话起用）；占位符必须原样保留，删了渲染翻车自动回落默认模板。
    </p>

    <div v-if="loading" class="empty">加载中…</div>
    <div v-else-if="error" class="empty">{{ error }}</div>

    <n-card v-for="p in prompts" :key="p.name" class="pcard" size="small">
      <div class="phead">
        <b>{{ p.label }}</b>
        <span class="pname">{{ p.name }}</span>
        <n-tag v-if="p.overridden" size="small" round bordered class="warn-tag">已覆盖默认</n-tag>
        <n-tag v-else size="small" round bordered>默认值</n-tag>
      </div>
      <div class="sub">{{ p.description }}</div>
      <div v-if="p.placeholders.length" class="ph">
        <code v-for="x in p.placeholders" :key="x">{{ '{' + x + '}' }}</code>
        <span class="mini">占位符必须保留</span>
      </div>
      <n-input
        v-model:value="drafts[p.name]"
        type="textarea"
        :autosize="{ minRows: 6 }"
        spellcheck="false"
        class="prompt-text"
      />
      <div class="btnrow">
        <n-button size="small" type="primary" @click="save(p.name)">保存覆盖</n-button>
        <n-popconfirm @positive-click="reset(p.name)">
          <template #trigger>
            <n-button size="small" quaternary :disabled="!p.overridden">恢复默认</n-button>
          </template>
          确定恢复默认模板？当前覆盖将丢弃。
        </n-popconfirm>
        <span class="mini hint">{{ hints[p.name] }}</span>
      </div>
    </n-card>
  </div>
</template>

<style scoped>
.tip {
  font-size: 12px;
  color: var(--tz-muted);
  margin: 0 0 12px;
}
.pcard {
  margin-bottom: 14px;
}
.runtime-card {
  margin-bottom: 14px;
}
.phead {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 4px;
}
.pname {
  font-family: var(--tz-font-mono);
  font-size: 11.5px;
  color: var(--tz-muted);
}
.sub {
  color: var(--tz-muted);
  font-size: 13px;
  margin-bottom: 10px;
}
.ph {
  display: flex;
  gap: 6px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.ph code {
  font-family: var(--tz-font-mono);
  font-size: 11.5px;
  background: var(--tz-surface-soft);
  border: 1px solid var(--tz-line);
  border-radius: 6px;
  padding: 2px 7px;
  color: var(--tz-accent);
}
.prompt-text {
  font-family: var(--tz-font-mono);
  font-size: 12.5px;
}
.btnrow {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-top: 10px;
}
.mini {
  font-size: 12px;
  color: var(--tz-muted);
}
.warn-tag {
  color: var(--tz-warn);
  border-color: rgba(242, 198, 107, 0.4);
}
.empty {
  padding: 30px;
  text-align: center;
  color: var(--tz-muted);
}
</style>
