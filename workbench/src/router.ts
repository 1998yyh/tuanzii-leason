import { createRouter, createWebHistory } from 'vue-router'
import { installGuard } from './auth/guard'
import ConsoleShell from './components/ConsoleShell.vue'
import LoginPage from './pages/LoginPage.vue'
import ProcessPage from './pages/ProcessPage.vue'
import ReviewPage from './pages/ReviewPage.vue'
import CoursesPage from './pages/CoursesPage.vue'
import CourseFormPage from './pages/CourseFormPage.vue'
import GatePage from './pages/GatePage.vue'
import SettingsPage from './pages/SettingsPage.vue'
import TasksPage from './pages/TasksPage.vue'

// 九条 SPA 路由（issues/0008 决策 3 定稿）：一级四菜单 + 详情三页 + login + 通配重定向
// meta.menuKey：侧导航高亮归位——详情页不占一级导航，高亮归位「任务」
// 页面占位形态：0011–0016 逐页替换为真页面
export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: LoginPage, meta: { title: '登录' } },
    {
      path: '/',
      component: ConsoleShell,
      children: [
        { path: '', component: CoursesPage, meta: { title: '课程', menuKey: '/' } },
        { path: 'tasks', component: TasksPage, meta: { title: '任务', menuKey: '/tasks' } },
        { path: 'course/new', component: CourseFormPage, meta: { title: '新建课程', menuKey: '/course/new' } },
        { path: 'settings', component: SettingsPage, meta: { title: 'Agent 设置', menuKey: '/settings' } },
        { path: 'process/:id', component: ProcessPage, meta: { title: '过程', menuKey: '/tasks' } },
        { path: 'review/:id', component: ReviewPage, meta: { title: '验收', menuKey: '/tasks' } },
        { path: 'gate/:id', component: GatePage, meta: { title: '闸门', menuKey: '/tasks' } },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

installGuard(router)
