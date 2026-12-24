import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import './style.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/connect", component: App },
    { path: "/notes", component: App },
    { path: '/', component: App },
    { path: '/tasks', component: App },
    { path: '/subjects', component: App },
    { path: '/subjects/:code(101|201|306)', component: App },
    { path: '/:pathMatch(.*)*', redirect: '/' }
  ]
})
createApp(App).use(router).mount('#app')
