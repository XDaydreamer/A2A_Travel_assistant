<template>
  <div class="chat-layout">
    <!-- 侧边栏 -->
    <SessionSidebar
      :conversations="conversations"
      :active-id="activeConversationId"
      :collapsed="sidebarCollapsed"
      @select="selectConversation"
      @create="createNewConversation"
      @delete="handleDeleteConversation"
      @toggle="sidebarCollapsed = !sidebarCollapsed"
    />

    <!-- 主内容区 -->
    <div class="main-area">
      <ChatMain
        v-if="activeConversationId"
        :key="activeConversationId"
        :conversation-id="activeConversationId"
        @plan-click="goToPlanSetup"
        @plan-ready="handlePlanReady"
      />
      <div v-else class="welcome-container">
        <div class="welcome-content">
          <div class="welcome-icon">✈️</div>
          <h1>HelloAgents 智能旅行助手</h1>
          <p>点击左侧「+ 新建会话」开始对话，或选择历史会话继续</p>
          <a-button type="primary" size="large" class="start-btn" @click="createNewConversation">
            开始新对话
          </a-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { message } from 'ant-design-vue'
import SessionSidebar from '@/components/SessionSidebar.vue'
import ChatMain from '@/views/ChatMain.vue'
import { getConversations, createConversation, deleteConversation } from '@/services/api'
import type { Conversation } from '@/types'

const router = useRouter()
const route = useRoute()
const conversations = ref<Conversation[]>([])
const activeConversationId = ref<string>('')
const sidebarCollapsed = ref(false)

onMounted(async () => {
  await loadConversations()
})

// 从 URL 读取 conversation_id 并自动选中
function syncFromUrl() {
  const cid = route.query.conversation_id as string
  if (cid) {
    activeConversationId.value = cid
    // 清除 URL 参数避免重复选中
    router.replace({ query: {} })
  }
}
syncFromUrl()
watch(() => route.query.conversation_id, () => syncFromUrl())

async function loadConversations() {
  try {
    const res = await getConversations()
    if (res.success && res.data) {
      conversations.value = res.data
    }
  } catch (err: any) {
    console.error('加载会话列表失败:', err)
  }
}

async function createNewConversation() {
  try {
    const res = await createConversation()
    if (res.success && res.data) {
      conversations.value.unshift(res.data)
      activeConversationId.value = res.data.id
    }
  } catch (err: any) {
    message.error('创建会话失败: ' + err.message)
  }
}

function selectConversation(id: string) {
  activeConversationId.value = id
}

async function handleDeleteConversation(id: string) {
  try {
    await deleteConversation(id)
    conversations.value = conversations.value.filter(c => c.id !== id)
    if (activeConversationId.value === id) {
      activeConversationId.value = ''
    }
    message.success('会话已删除')
  } catch (err: any) {
    message.error('删除失败: ' + err.message)
  }
}

function goToPlanSetup() {
  if (activeConversationId.value) {
    router.push(`/plan-setup?conversation_id=${activeConversationId.value}`)
  }
}

function handlePlanReady(planId: string) {
  router.push(`/plan-result/${planId}`)
}
</script>

<style scoped>
.chat-layout {
  display: flex;
  height: 100vh;
  background: linear-gradient(135deg, #f5f7fa 0%, #e8ecf1 100%);
  overflow: hidden;
}

.main-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.welcome-container {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

.welcome-content {
  text-align: center;
  animation: fadeInUp 0.6s ease-out;
}

.welcome-icon {
  font-size: 80px;
  margin-bottom: 24px;
  animation: float 3s ease-in-out infinite;
}

@keyframes float {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-15px); }
}

.welcome-content h1 {
  font-size: 32px;
  font-weight: 700;
  color: #1a1a2e;
  margin-bottom: 12px;
  background: linear-gradient(135deg, #667eea, #764ba2);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.welcome-content p {
  font-size: 16px;
  color: #888;
  margin-bottom: 32px;
}

.start-btn {
  height: 48px;
  border-radius: 24px;
  padding: 0 40px;
  font-size: 16px;
  font-weight: 600;
  background: linear-gradient(135deg, #667eea, #764ba2);
  border: none;
  box-shadow: 0 8px 24px rgba(102, 126, 234, 0.3);
}

.start-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 32px rgba(102, 126, 234, 0.4);
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(30px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
