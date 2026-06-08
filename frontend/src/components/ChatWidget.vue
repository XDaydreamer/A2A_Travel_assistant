<template>
  <!-- 悬浮按钮 -->
  <div class="chat-widget-fab" v-if="!open" @click="open = true">
    <span class="fab-icon">💬</span>
    <span class="fab-label">AI助手</span>
  </div>

  <!-- 聊天窗口 -->
  <transition name="slide-up">
    <div v-if="open" class="chat-widget">
      <div class="widget-header">
        <span>🤖 旅行助手</span>
        <span class="widget-close" @click="open = false">×</span>
      </div>
      <div class="widget-messages" ref="widgetMessages">
        <div
          v-for="(msg, i) in widgetMessagesList"
          :key="i"
          class="widget-msg"
          :class="{ user: msg.role === 'user', assistant: msg.role === 'assistant' }"
        >
          <div class="widget-bubble">{{ msg.content }}</div>
        </div>
        <div v-if="isWidgetStreaming" class="widget-msg assistant">
          <div class="widget-bubble">
            {{ widgetStreamContent }}
            <span class="stream-cursor">|</span>
          </div>
        </div>
        <div ref="widgetBottom"></div>
      </div>
      <div class="widget-input-area">
        <a-textarea
          v-model:value="widgetInput"
          :auto-size="{ minRows: 1, maxRows: 3 }"
          placeholder="输入反馈或新需求..."
          :disabled="isWidgetStreaming"
          @pressEnter="handleWidgetEnter"
        />
        <a-button
          type="primary"
          size="small"
          :disabled="!widgetInput.trim() || isWidgetStreaming"
          @click="sendWidgetMessage"
        >
          发送
        </a-button>
      </div>
    </div>
  </transition>
</template>

<script setup lang="ts">
import { ref, nextTick } from 'vue'
import { createChatStream } from '@/services/api'

const props = defineProps<{
  conversationId: string
  planId: string
}>()

const emit = defineEmits<{
  replan: [planId: string]
}>()

const open = ref(false)
const widgetInput = ref('')
const widgetMessagesList = ref<{ role: string; content: string }[]>([])
const isWidgetStreaming = ref(false)
const widgetStreamContent = ref('')
const widgetMessages = ref<HTMLElement>()
const widgetBottom = ref<HTMLElement>()
function scrollWidgetToBottom() {
  nextTick(() => {
    widgetBottom.value?.scrollIntoView({ behavior: 'smooth' })
  })
}

function handleWidgetEnter(e: KeyboardEvent) {
  if (!e.shiftKey) {
    e.preventDefault()
    sendWidgetMessage()
  }
}

function sendWidgetMessage() {
  const text = widgetInput.value.trim()
  if (!text || isWidgetStreaming.value) return

  widgetMessagesList.value.push({ role: 'user', content: text })
  widgetInput.value = ''
  widgetStreamContent.value = ''
  isWidgetStreaming.value = true
  scrollWidgetToBottom()

  // 检测重规划意图
  const replanKeywords = ['不满意', '修改', '改', '重新规划', '重来', '换', '不好']
  const isReplan = replanKeywords.some(kw => text.includes(kw))

  createChatStream(
    props.conversationId,
    text,
    (token) => {
      widgetStreamContent.value += token
      scrollWidgetToBottom()
    },
    (_msgId) => {
      // 完成
      if (widgetStreamContent.value) {
        widgetMessagesList.value.push({ role: 'assistant', content: widgetStreamContent.value })
      }
      widgetStreamContent.value = ''
      isWidgetStreaming.value = false


      // 如果是重规划，触发重规划
      if (isReplan) {
        emit('replan', props.planId)
      }
    },
    (planId) => {
      // 规划完成
      if (widgetStreamContent.value) {
        widgetMessagesList.value.push({ role: 'assistant', content: widgetStreamContent.value })
      }
      widgetStreamContent.value = ''
      isWidgetStreaming.value = false
      emit('replan', planId)
    },
    (error) => {
      widgetStreamContent.value += ` [错误: ${error}]`
      isWidgetStreaming.value = false
    }
  )
}

</script>

<style scoped>
.chat-widget-fab {
  position: fixed;
  right: 28px;
  bottom: 28px;
  width: 56px;
  height: 56px;
  border-radius: 28px;
  background: linear-gradient(135deg, #667eea, #764ba2);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 8px 24px rgba(102, 126, 234, 0.35);
  z-index: 100;
  transition: all 0.3s;
  overflow: hidden;
  white-space: nowrap;
  padding: 0 16px;
}

.chat-widget-fab:hover {
  width: auto;
  box-shadow: 0 12px 32px rgba(102, 126, 234, 0.45);
  transform: translateY(-2px);
}

.fab-icon {
  font-size: 22px;
}

.fab-label {
  margin-left: 8px;
  font-size: 14px;
  font-weight: 500;
  display: none;
}

.chat-widget-fab:hover .fab-label {
  display: inline;
}

.chat-widget {
  position: fixed;
  right: 24px;
  bottom: 24px;
  width: 380px;
  height: 520px;
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.18);
  display: flex;
  flex-direction: column;
  z-index: 101;
  overflow: hidden;
}

.slide-up-enter-active {
  transition: all 0.3s ease-out;
}

.slide-up-leave-active {
  transition: all 0.2s ease-in;
}

.slide-up-enter-from,
.slide-up-leave-to {
  opacity: 0;
  transform: translateY(20px) scale(0.95);
}

.widget-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background: linear-gradient(135deg, #667eea, #764ba2);
  color: #fff;
  font-weight: 600;
  font-size: 15px;
}

.widget-close {
  cursor: pointer;
  font-size: 20px;
  line-height: 1;
}

.widget-messages {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
  background: #f8f9fb;
}

.widget-msg {
  margin-bottom: 10px;
  display: flex;
}

.widget-msg.user {
  justify-content: flex-end;
}

.widget-bubble {
  max-width: 85%;
  padding: 8px 14px;
  border-radius: 14px;
  font-size: 13px;
  line-height: 1.5;
}

.widget-msg.user .widget-bubble {
  background: linear-gradient(135deg, #667eea, #764ba2);
  color: #fff;
  border-bottom-right-radius: 4px;
}

.widget-msg.assistant .widget-bubble {
  background: #fff;
  color: #333;
  border: 1px solid #eee;
  border-bottom-left-radius: 4px;
}

.stream-cursor {
  animation: blink 0.8s infinite;
}

@keyframes blink {
  0%, 50% { opacity: 1; }
  51%, 100% { opacity: 0; }
}

.widget-input-area {
  display: flex;
  gap: 8px;
  padding: 10px 12px;
  border-top: 1px solid #f0f0f0;
  align-items: flex-end;
}

.widget-input-area :deep(.ant-input) {
  border-radius: 10px;
  font-size: 13px;
}
</style>
