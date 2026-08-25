<script setup lang="ts">
// 📚 课程页：门户已上线课程手风琴卡片（旧壳 home 课程 tab 语义对齐）
// 展开见简介 + 「打开课程 →」门户外链（新窗口）；无 PORTAL_BASE_URL 时出提示（旧壳同语义）
import { onMounted, ref } from 'vue'
import { NButton, NCard, NTag } from 'naive-ui'
import { courseUrl, fetchCourses, type CourseItem } from '../api/courses'
import { errorText } from '../auth/fetch'

const courses = ref<CourseItem[]>([])
const portalBase = ref<string | null>(null)
const loading = ref(true)
const error = ref('')
const expanded = ref<string | null>(null)

onMounted(load)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const { courses: list, portalBaseUrl } = await fetchCourses()
    courses.value = list
    portalBase.value = portalBaseUrl
  } catch (e) {
    const msg = errorText(e)
    if (msg) error.value = msg
  } finally {
    loading.value = false
  }
}

function toggle(idx: number): void {
  expanded.value = expanded.value === String(idx) ? null : String(idx)
}
</script>

<template>
  <div class="courses-page">
    <div v-if="loading" class="empty">加载中…</div>
    <div v-else-if="error" class="empty">{{ error }}</div>
    <div v-else-if="courses.length === 0" class="empty">
      门户上还没有课程——去「✚ 新建课程」开一门。
    </div>

    <n-card
      v-for="(c, idx) in courses"
      :key="idx"
      class="course"
      :class="{ sel: expanded === String(idx) }"
      size="small"
      @click="toggle(idx)"
    >
      <div class="head">
        <b>{{ c.title }}</b>
        <n-tag v-if="c.status" size="small" round bordered>{{ c.status }}</n-tag>
        <span class="mini right">{{ c.moduleCount ?? '?' }} 模块 · {{ c.lessonCount ?? '?' }} 章</span>
      </div>
      <div v-if="c.subtitle" class="sub2">{{ c.subtitle }}</div>

      <div v-if="expanded === String(idx)" class="detail" @click.stop>
        <p v-if="c.description">{{ c.description }}</p>
        <n-button
          v-if="courseUrl(portalBase, c.path)"
          tag="a"
          :href="courseUrl(portalBase, c.path)!"
          target="_blank"
          rel="noopener"
          size="small"
          type="primary"
        >
          打开课程 →
        </n-button>
        <span v-else class="mini">
          课程路径：{{ c.path ?? '未知' }}——配置 PORTAL_BASE_URL 环境变量后此处出跳转链接。
        </span>
      </div>
    </n-card>
  </div>
</template>

<style scoped>
.course {
  margin-bottom: 10px;
  cursor: pointer;
}
.course.sel {
  border-color: var(--tz-accent);
}
.head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.head .right {
  margin-left: auto;
}
.sub2 {
  color: var(--tz-muted);
  font-size: 12.5px;
  margin-top: 2px;
}
.detail {
  margin-top: 12px;
  border-top: 1px solid var(--tz-line);
  padding-top: 12px;
  font-size: 13.5px;
  color: var(--tz-muted-strong);
}
.detail p {
  margin: 0 0 12px;
}
.mini {
  font-size: 12px;
  color: var(--tz-muted);
}
.empty {
  padding: 30px;
  text-align: center;
  color: var(--tz-muted);
}
</style>
