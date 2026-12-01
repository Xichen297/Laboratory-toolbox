import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView,
    },
    {
      path: '/papers',
      name: 'papers',
      component: () => import('../views/PapersView.vue'),
    },
    {
      path: '/paper/:id',
      name: 'paper-detail',
      component: () => import('../views/DetailView.vue'),
    },
    {
      path: '/authors',
      name: 'authors',
      component: () => import('../views/AuthorsView.vue'),
    },
    {
      path: '/author/:name',
      name: 'author-detail',
      component: () => import('../views/AuthorDetailView.vue'),
    },
  ],
})

export default router
