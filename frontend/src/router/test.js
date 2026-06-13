import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/test/feynman',
      name: 'TestFeynman',
      component: () => import('@/views/test/TestFeynman.vue')
    }
  ]
})

export default router