<template>
  <div class="chat-main">
    <!-- 顶部栏 -->
    <div class="chat-header">
      <div class="header-left">
        <span class="header-title">{{ conversationTitle || '对话' }}</span>
      </div>
      <div class="header-right">
        <a-button class="plan-btn" @click="$emit('planClick')">
          <span class="plan-icon">🗺️</span>
          <span>旅行规划</span>
        </a-button>
      </div>
    </div>

    <!-- 消息列表 -->
    <div class="messages-container" ref="messagesContainer">
      <div
        v-if="loadingHistory"
        class="loading-history"
      >
        <a-spin size="small" />
        <span>加载历史消息...</span>
      </div>

      <ChatBubble
        v-for="(msg, idx) in messages"
        :key="msg.id || idx"
        :role="msg.role"
        :content="msg.content"
        :is-streaming="idx === messages.length - 1 && isStreaming && msg.role === 'assistant'"
        @plan-click="handlePlanClick"
      />

      <!-- 加载/生成中指示器 -->
      <div v-if="isStreaming && messages.length > 0" class="typing-indicator">
        <span class="dot"></span>
        <span class="dot"></span>
        <span class="dot"></span>
      </div>

      <div ref="bottomRef"></div>
    </div>

    <!-- 输入区 -->
    <ChatInput
      :disabled="isStreaming"
      @send="sendMessage"
      @stop="stopStreaming"
      :is-streaming="isStreaming"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick, watch, onMounted } from 'vue'
import ChatBubble from '@/components/ChatBubble.vue'
import ChatInput from '@/components/ChatInput.vue'
import { getMessages, getConversations, createChatStream } from '@/services/api'
import type { Message as MessageType } from '@/types'

const props = defineProps<{
  conversationId: string
}>()

const emit = defineEmits<{
  planClick: []
  planReady: [planId: string]
}>()

const messages = ref<MessageType[]>([])
const isStreaming = ref(false)
const loadingHistory = ref(false)
const conversationTitle = ref('')
const messagesContainer = ref<HTMLElement>()
const bottomRef = ref<HTMLElement>()
let abortController: AbortController | null = null

onMounted(async () => {
  await loadHistory()
  scrollToBottom()
})

watch(() => props.conversationId, async () => {
  messages.value = []
  await loadHistory()
  scrollToBottom()
})

async function loadHistory() {
  loadingHistory.value = true
  try {
    const res = await getMessages(props.conversationId)
    if (res.success && res.data) {
      messages.value = res.data
    }

    // 获取会话标题
    const convRes = await getConversations()
    if (convRes.success && convRes.data) {
      const conv = convRes.data.find(c => c.id === props.conversationId)
      if (conv) conversationTitle.value = conv.title
    }
  } catch (err: any) {
    console.error('加载历史消息失败:', err)
  } finally {
    loadingHistory.value = false
  }
}

function sendMessage(content: string) {
  if (!content.trim() || isStreaming.value) return

  // 添加用户消息到界面
  const userMsg: MessageType = {
    id: '',
    conversation_id: props.conversationId,
    role: 'user',
    content: content.trim(),
    created_at: new Date().toISOString(),
  }
  messages.value.push(userMsg)

  // 添加助手占位消息
  const assistantMsg: MessageType = {
    id: '',
    conversation_id: props.conversationId,
    role: 'assistant',
    content: '',
    created_at: new Date().toISOString(),
  }
  messages.value.push(assistantMsg)
  const assistantIndex = messages.value.length - 1

  isStreaming.value = true
  nextTick(() => scrollToBottom())

  // 创建 SSE 流
  abortController = createChatStream(
    props.conversationId,
    content.trim(),
    (token: string) => {
      // 流式 token
      messages.value[assistantIndex].content += token
      nextTick(() => scrollToBottom())
    },
    (messageId: string) => {
      // 消息完成
      messages.value[assistantIndex].id = messageId
      isStreaming.value = false
      abortController = null
    },
    (planId: string) => {
      // 规划完成
      isStreaming.value = false
      abortController = null
      emit('planReady', planId)
    },
    (error: string) => {
      // 错误
      messages.value[assistantIndex].content += `\n\n[错误: ${error}]`
      isStreaming.value = false
      abortController = null
    }
  )
}

function stopStreaming() {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
  isStreaming.value = false
}

function handlePlanClick(planId: string) {
  emit('planReady', planId)
}

function scrollToBottom() {
  nextTick(() => {
    bottomRef.value?.scrollIntoView({ behavior: 'smooth' })
  })
}
</script>

<style scoped>
.chat-main {
  display: flex;
  flex-direction: column;
  height: 100vh;
  background: #fff;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 24px;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid #f0f0f0;
  z-index: 5;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.header-title {
  font-size: 17px;
  font-weight: 600;
  color: #1a1a2e;
  max-width: 300px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.plan-btn {
  height: 38px;
  border-radius: 19px;
  padding: 0 20px;
  font-size: 14px;
  font-weight: 500;
  background: linear-gradient(135deg, #ff9a56, #ff6b6b);
  border: none;
  color: #fff !important;
  box-shadow: 0 4px 12px rgba(255, 107, 107, 0.25);
  transition: all 0.3s;
}

.plan-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 20px rgba(255, 107, 107, 0.35);
  color: #fff !important;
}

.plan-icon {
  margin-right: 6px;
}

.messages-container {
  flex: 1;
  overflow-y: auto;
  padding: 20px 24px;
  background: linear-gradient(180deg, #fafbfc 0%, #fff 100%);
}

.loading-history {
  text-align: center;
  padding: 20px;
  color: #999;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.typing-indicator {
  display: flex;
  gap: 4px;
  padding: 12px 16px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #c4c4c4;
  animation: typing 1.4s infinite ease-in-out;
}

.dot:nth-child(2) { animation-delay: 0.2s; }
.dot:nth-child(3) { animation-delay: 0.4s; }

@keyframes typing {
  0%, 60%, 100% {
    transform: translateY(0);
    opacity: 0.4;
  }
  30% {
    transform: translateY(-6px);
    opacity: 1;
  }
}
</style>
