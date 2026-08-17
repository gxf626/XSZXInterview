import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useUserStore } from '@/stores/user'

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/login' },
  { path: '/login', component: () => import('@/views/auth/LoginView.vue'), meta: { public: true } },
  { path: '/change-password', component: () => import('@/views/auth/ChangePasswordView.vue') },
  {
    path: '/student',
    component: () => import('@/layouts/StudentLayout.vue'),
    meta: { roles: ['student'] },
    children: [
      { path: '', component: () => import('@/views/student/HomeView.vue') },
      { path: 'profile', component: () => import('@/views/student/ProfileView.vue') },
      { path: 'resume', component: () => import('@/views/student/ResumeView.vue') },
      { path: 'interview/new', component: () => import('@/views/student/InterviewNewView.vue') },
      { path: 'interview/:id', component: () => import('@/views/student/InterviewRoomView.vue') },
      { path: 'interview/:id/report', component: () => import('@/views/student/ReportView.vue') },
      { path: 'history', component: () => import('@/views/student/HistoryView.vue') },
    ],
  },
  {
    path: '/teacher',
    component: () => import('@/layouts/TeacherLayout.vue'),
    meta: { roles: ['teacher'] },
    children: [
      { path: '', component: () => import('@/views/teacher/HomeView.vue') },
      { path: 'classes', component: () => import('@/views/teacher/ClassesView.vue') },
      { path: 'classes/:id/students', component: () => import('@/views/teacher/StudentsView.vue') },
      { path: 'students/:id', component: () => import('@/views/teacher/StudentDetailView.vue') },
      { path: 'resume-templates', component: () => import('@/views/teacher/ResumeTemplatesView.vue') },
    ],
  },
  {
    path: '/admin',
    component: () => import('@/layouts/AdminLayout.vue'),
    meta: { roles: ['admin'] },
    children: [
      { path: '', redirect: '/admin/users' },
      { path: 'users', component: () => import('@/views/admin/UsersView.vue') },
      { path: 'classes', component: () => import('@/views/admin/ClassesView.vue') },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to) => {
  const store = useUserStore()
  if (to.meta.public) return true
  if (!store.isLogin) return '/login'
  if (store.user?.must_change_password && to.path !== '/change-password') {
    return '/change-password'
  }
  const roles = to.matched.find((r) => r.meta.roles)?.meta.roles as string[] | undefined
  if (roles && store.user && !roles.includes(store.user.role)) {
    if (store.user.role === 'admin') return '/admin/users'
    if (store.user.role === 'teacher') return '/teacher'
    return '/student'
  }
  return true
})

export default router
