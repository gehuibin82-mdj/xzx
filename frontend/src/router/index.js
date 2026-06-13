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
          path: 'knowledge',
          name: 'StudentKnowledge',
          component: () => import('@/views/student/StudentKnowledge.vue'),
          meta: { title: '知识中心', requiresAuth: true }
        },
        {
          path: 'subjects',
          redirect: '/student/knowledge'
        },
        {
          path: 'feynman',
          redirect: '/student/wrong-questions'
        },
        {
          path: 'reviews',
          redirect: '/student/wrong-questions'
        },
        {
          path: 'wrong-questions/:studentId?',
          name: 'StudentWrongQuestions',
          component: () => import('@/views/student/StudentWrongQuestionsSimple.vue')
        },
        {
          path: 'schedule',
          name: 'StudentSchedule',
          component: () => import(/* webpackChunkName: "student-schedule" */ '@/views/student/StudentSchedule.vue')
        },

        {
          path: 'english-player',
          name: 'EnglishPlayer',
          component: () => import('@/views/student/EnglishPlayer/index.vue'),
          meta: { title: '英语播放器', requiresAuth: true }
        },
        {
          path: 'word-book',
          name: 'WordBook',
          component: () => import('@/views/student/WordBook.vue'),
          meta: { title: '生词本', requiresAuth: true }
        },
        // AI智能推荐已删除，首页已有相同功能
        // {
        //   path: 'recommendations',
        //   name: 'StudentRecommendations',
        //   component: () => import('@/views/student/StudentRecommendations.vue'),
        //   meta: { title: 'AI推荐', requiresAuth: true }
        // },
        {
          path: 'ai-assistant',
          name: 'AIController',
          component: () => import('@/views/student/AIController.vue'),
          meta: { title: 'AI助手', requiresAuth: true }
        },

        {
          path: 'practice',
          name: 'StudentPractice',
          component: () => import(/* webpackChunkName: "student-practice" */ '@/views/student/StudentPractice.vue')
        },
        {
          path: 'quiz-stats',
          redirect: '/student/practice?mode=stats'
        },
        {
          path: 'learning-path',
          redirect: '/student/knowledge'
        },
        // 荣誉殿堂功能待开发，暂时隐藏路由
        // {
        //   path: 'glory',
        //   name: 'StudentGlory',
        //   component: () => import(/* webpackChunkName: "student-glory" */ '@/views/student/StudentGlory.vue')
        // },
        {
          path: 'homeworks',
          name: 'StudentHomeworks',
          component: () => import(/* webpackChunkName: "student-homeworks" */ '@/views/student/StudentExams.vue'),
          meta: { title: '我的作业' }
        },
        {
          path: 'homework-taking/:homeworkId',
          name: 'StudentHomeworkTaking',
          component: () => import(/* webpackChunkName: "student-homework-taking" */ '@/views/student/StudentExamTaking.vue'),
          meta: { title: '做作业' }
        },
        {
          path: 'homework-result/:homeworkId',
          name: 'StudentHomeworkResult',
          component: () => import(/* webpackChunkName: "student-homework-result" */ '@/views/student/StudentExamResult.vue'),
          meta: { title: '作业结果' }
        },
        {
          path: 'exams',
          redirect: '/student/homeworks'
        },
        {
          path: 'exam-taking/:examId',
          redirect: to => `/student/homework-taking/${to.params.examId}`
        },
        {
          path: 'exam-result/:examId',
          redirect: to => `/student/homework-result/${to.params.examId}`
        },
        {
          path: 'profile',
          name: 'StudentProfile',
          component: () => import(/* webpackChunkName: "student-profile" */ '@/views/student/StudentProfile.vue')
        }
      ]
    },
    // 开发测试页（仅管理员可访问）
    {
      path: '/dev/chart-demo',
      name: 'ChartDemo',
      component: () => import(/* webpackChunkName: "chart-demo" */ '@/views/dev/ChartDemo.vue'),
      meta: { requiresAuth: true, role: 'admin' }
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
          path: 'questions',
          name: 'AdminQuestions',
          component: () => import(/* webpackChunkName: "admin-questions" */ '@/views/admin/AdminQuestions.vue')
        },
        {
          path: 'backup',
          name: 'AdminBackup',
          component: () => import(/* webpackChunkName: "admin-backup" */ '@/views/admin/AdminBackup.vue')
        },
        {
          path: 'exams',
          name: 'AdminExams',
          component: () => import(/* webpackChunkName: "admin-exams" */ '@/views/admin/AdminExams.vue'),
          meta: { title: '考试管理' }
        },
        {
          path: 'learning-materials',
          name: 'AdminLearningMaterials',
          component: () => import(/* webpackChunkName: "admin-learning-materials" */ '@/views/admin/AdminLearningMaterials.vue'),
          meta: { title: '学习中心管理' }
        }
      ]
    },
    // 教师端
    {
      path: '/teacher',
      component: () => import(/* webpackChunkName: "teacher-layout" */ '@/views/teacher/TeacherLayout.vue'),
      meta: { requiresAuth: true, role: 'teacher' },
      children: [
        {
          path: '',
          redirect: '/teacher/classes'
        },
        {
          path: 'classes',
          name: 'TeacherClasses',
          component: () => import(/* webpackChunkName: "teacher-classes" */ '@/views/teacher/TeacherClasses.vue'),
          meta: { title: '班级管理' }
        },
        {
          path: 'tasks',
          name: 'TeacherTasks',
          component: () => import(/* webpackChunkName: "teacher-tasks" */ '@/views/teacher/TeacherTasks.vue'),
          meta: { title: '学习任务' }
        },
        {
          path: 'stats',
          name: 'TeacherStats',
          component: () => import(/* webpackChunkName: "teacher-stats" */ '@/views/teacher/TeacherStats.vue'),
          meta: { title: '班级概况' }
        },
        {
          path: 'homework',
          name: 'TeacherHomework',
          component: () => import(/* webpackChunkName: "teacher-homework" */ '@/views/teacher/TeacherHomework.vue'),
          meta: { title: '作业管理' }
        }
      ]
    },
// 404 通配路由（必须在最后）
    {
      path: '/:pathMatch(.*)*',
      name: 'NotFound',
      component: () => import('@/views/NotFound.vue'),
      meta: { title: '页面不存在' }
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

    // 放行：管理员以学生身份访问错题页面（带 studentId 参数）
    if (to.path.startsWith('/student/wrong-questions') && role === 'admin') {
      return true
    }

    if (role === 'admin') return '/admin/dashboard'
    if (role === 'teacher') return '/teacher/classes'
    // if (role === 'parent') return '/parent/bind'  // 家长端已删除
    if (role === 'student') return '/student/dashboard'
    return '/login'
  }

  // 放行
  return true
})

export default router
