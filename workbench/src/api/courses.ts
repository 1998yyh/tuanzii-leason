import { fetchAuth } from '../auth/fetch'

// 课程域 API 薄封装（纯 fetchAuth 调用，无状态）
export interface CourseItem {
  title: string
  subtitle?: string | null
  description?: string | null
  status?: string | null
  path?: string | null
  moduleCount?: number | null
  lessonCount?: number | null
}

export interface CoursesResult {
  courses: CourseItem[]
  portalBaseUrl: string | null
}

export async function fetchCourses(): Promise<CoursesResult> {
  const resp = await fetchAuth('/api/courses')
  if (!resp.ok) throw new Error(`加载课程列表失败（${resp.status}）`)
  const body = (await resp.json()) as { courses: CourseItem[]; portal_base_url?: string | null }
  return { courses: body.courses ?? [], portalBaseUrl: body.portal_base_url ?? null }
}

// 门户课程链接：base 去尾斜杠 + path（旧壳同规则）；无 base 或 path 返回 null
export function courseUrl(base: string | null, path?: string | null): string | null {
  if (!base || !path) return null
  return `${base.replace(/\/+$/, '')}/${path}`
}
