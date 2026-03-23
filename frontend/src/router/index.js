import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '@/stores/user'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      redirect: '/login'
    },
    {
      path: '/login',
      name: 'login',
      component: () => import(/* webpackChunkName: "login" */ '@/views/LoginView.vue')
    },
    // 学生端
    {
      path: '/student',
      component: () => import(/* webpackChunkName: "student-layout" */ '@/views/student/StudentLayout.vue'),
      meta: { requiresAuth: true, role: 'student' },
      children: [
        {
          path: '',
          redirect: '/student/dashboard'
        },
        {
          path: 'dashboard',
          name: 'StudentDashboard',
          component: () => import(/* webpackChunkName: "student-dashboard" */ '@/views/student/StudentDashboard.vue')
        },
        {
          path: 'subjects',
          name: 'StudentSubjects',
          component: () => import(/* webpackChunkName: "student-subjects" */ '@/views/student/StudentSubjects.vue')
        },
        {
          path: 'feynman',
          name: 'StudentFeynman',
          component: () => import(/* webpackChunkName: "student-feynman" */ '@/views/student/StudentFeynman.vue')
        },
        {
          path: 'reviews',
          name: 'StudentReviews',
          component: () => import(/* webpackChunkName: "student-reviews" */ '@/views/student/StudentReviews.vue')
        },
        {
          path: 'wrong-questions',
          name: 'StudentWrongQuestions',
          component: () => import(/* webpackChunkName: "student-wrong" */ '@/views/student/StudentWrongQuestions.vue')
        }
      ]
    },
    // 语音组件测试页（开发调试用，仅管理员可访问）
    {
      path: '/voice-test',
      name: 'VoiceTest',
      component: () => import(/* webpackChunkName: "voice-test" */ '@/views/VoiceTest.vue'),
      meta: { requiresAuth: true, role: 'admin' }
    },
    // 管理员端
    {
      path: '/admin',
      component: () => import(/* webpackChunkName: "admin-layout" */ '@/views/admin/AdminLayout.vue'),
      meta: { requiresAuth: true, role: 'admin' },
      children: [
        {
          path: '',
          redirect: '/admin/dashboard'
        },
        {
          path: 'dashboard',
          name: 'AdminDashboard',
          component: () => import(/* webpackChunkName: "admin-dashboard" */ '@/views/admin/AdminDashboard.vue')
        },
        {
          path: 'students',
          name: 'AdminStudents',
          component: () => import(/* webpackChunkName: "admin-students" */ '@/views/admin/AdminStudents.vue')
        },
        {
          path: 'subjects',
          name: 'AdminSubjects',
          component: () => import(/* webpackChunkName: "admin-subjects" */ '@/views/admin/AdminSubjects.vue')
        },
        {
          path: 'knowledge',
          name: 'AdminKnowledge',
          component: () => import(/* webpackChunkName: "admin-knowledge" */ '@/views/admin/AdminKnowledge.vue')
        },
        {
          path: 'backup',
          name: 'AdminBackup',
          component: () => import(/* webpackChunkName: "admin-backup" */ '@/views/admin/AdminBackup.vue')
        }
      ]
    }
  ]
})

// 路由守卫（使用返回值写法，避免 Vue Router 4 废弃警告）
router.beforeEach((to, from) => {
  const userStore = useUserStore()

  // 未登录，跳转到登录页
  if (to.meta.requiresAuth && !userStore.token) {
    return '/login'
  }

  // 防护：如果有 token 但没有 userInfo（数据损坏或跨标签页状态混乱），清除并跳转登录
  if (to.meta.requiresAuth && userStore.token && !userStore.userInfo) {
    userStore.logout()
    return '/login'
  }

  // 已登录但角色不匹配，跳转到自己角色的首页
  if (to.meta.role && userStore.userInfo?.role !== to.meta.role) {
    const role = userStore.userInfo?.role
    if (role === 'admin') return '/admin/dashboard'
    if (role === 'student') return '/student/dashboard'
    return '/login'
  }

  // 放行
  return true
})

export default router
