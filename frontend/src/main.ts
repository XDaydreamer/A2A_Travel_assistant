import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import Antd from 'ant-design-vue'
import 'ant-design-vue/dist/reset.css'
import App from './App.vue'
import ChatLayout from './views/ChatLayout.vue'
import PlanSetup from './views/PlanSetup.vue'
import PlanResult from './views/PlanResult.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'Chat',
      component: ChatLayout,
    },
    {
      path: '/plan-setup',
      name: 'PlanSetup',
      component: PlanSetup,
    },
    {
      path: '/plan-result/:planId',
      name: 'PlanResult',
      component: PlanResult,
      props: true,
    },
  ],
})

const app = createApp(App)

app.use(router)
app.use(Antd)

app.mount('#app')
