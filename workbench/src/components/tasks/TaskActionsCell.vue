<script setup lang="ts">
// 单行操作：链接、重试、回收与恢复；状态变更一律通过事件交给列表容器。
import { computed } from 'vue'
import { NButton, NPopconfirm } from 'naive-ui'
import { RouterLink } from 'vue-router'
import { linkTarget, LINK_NAMES, statusMeta } from '../../domain/status'
import type { TaskItem } from '../../api/tasks'

interface Props {
  task: TaskItem
  activeTaskId: string | null
}

interface Emits {
  retry: [taskId: string]
  trash: [taskId: string]
  restore: [taskId: string]
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const links = computed(() =>
  statusMeta(props.task.status).links.map((kind) => ({
    kind,
    label: LINK_NAMES[kind] ?? kind,
    ...linkTarget(kind, props.task.id),
  })),
)
const busy = computed(() => props.activeTaskId === props.task.id)
</script>

<template>
  <div class="task-actions">
    <template v-if="task.status === 'deleted'">
      <n-button size="tiny" :loading="busy" @click="emit('restore', task.id)">恢复任务</n-button>
    </template>
    <template v-else>
      <template v-for="link in links" :key="link.kind">
        <a
          v-if="link.external"
          :href="link.to"
          target="_blank"
          rel="noopener"
          class="task-link"
        >
          {{ link.label }} →
        </a>
        <RouterLink v-else :to="link.to" class="task-link">{{ link.label }} →</RouterLink>
      </template>
      <n-button
        v-if="task.status === 'failed'"
        size="tiny"
        type="primary"
        secondary
        :loading="busy"
        @click="emit('retry', task.id)"
      >
        重试
      </n-button>
      <n-popconfirm v-if="task.can_trash" @positive-click="emit('trash', task.id)">
        <template #trigger>
          <n-button size="tiny" quaternary type="error" :disabled="busy">移入回收站</n-button>
        </template>
        任务、过程日志与工作区将保留七天，之后才会清理。确定移入回收站？
      </n-popconfirm>
    </template>
  </div>
</template>

<style scoped>
.task-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}
.task-link {
  color: var(--tz-accent);
  font-size: 12.5px;
  text-decoration: none;
}
</style>
