<template>
  <div class="bubble-row" :class="{ user: role === 'user', assistant: role === 'assistant' }">
    <!-- 头像 -->
    <div class="avatar">
      <span v-if="role === 'user'">👤</span>
      <span v-else>🤖</span>
    </div>

    <!-- 内容 -->
    <div class="bubble-content">
      <div class="bubble" :class="{ streaming: isStreaming }">
        <!-- 渲染 Markdown 风格的内容 -->
        <div v-if="role === 'assistant'" v-html="renderAssistantContent(content)" class="markdown-body"></div>
        <div v-else class="user-text">{{ content }}</div>

        <!-- 流式指示光标 -->
        <span v-if="isStreaming" class="stream-cursor">|</span>
      </div>

      <!-- 规划跳转链接 -->
      <div
        v-if="role === 'assistant' && hasPlanLink"
        class="plan-link-area"
      >
        <a-button
          type="primary"
          size="small"
          class="view-plan-btn"
          @click="handlePlanClick"
        >
          查看规划结果 →
        </a-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  role: 'user' | 'assistant' | 'system'
  content: string
  isStreaming?: boolean
}>()

const emit = defineEmits<{
  planClick: [planId: string]
}>()

const hasPlanLink = computed(() => {
  return props.content.includes('/plan-result/')
})

function extractPlanId(content: string): string | null {
  const match = content.match(/\/plan-result\/([a-f0-9-]+)/)
  return match ? match[1] : null
}

function handlePlanClick() {
  const planId = extractPlanId(props.content)
  if (planId) {
    emit('planClick', planId)
  }
}

function renderAssistantContent(content: string): string {
  if (!content) return ''

  let html = content
    // 代码块
    .replace(/```(\w*)\n([\s\S]*?)```/g, '<pre class="code-block"><code>$2</code></pre>')
    // 行内代码
    .replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>')
    // 粗体
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    // 斜体
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
    // 链接
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>')
    // 换行
    .replace(/\n/g, '<br>')
    // 列表项
    .replace(/(?:^|<br>)- (.+)/g, '<br>• $1')

  return html
}
</script>

<style scoped>
.bubble-row {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  animation: slideIn 0.3s ease-out;
}

.bubble-row.user {
  flex-direction: row-reverse;
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
  background: #f5f5f5;
}

.bubble-row.user .avatar {
  background: linear-gradient(135deg, #667eea, #764ba2);
}

.bubble-content {
  max-width: 72%;
  min-width: 60px;
}

.bubble {
  padding: 12px 16px;
  border-radius: 18px;
  font-size: 15px;
  line-height: 1.6;
  word-wrap: break-word;
  position: relative;
}

.bubble-row.user .bubble {
  background: linear-gradient(135deg, #667eea, #764ba2);
  color: #fff;
  border-bottom-right-radius: 4px;
}

.bubble-row.assistant .bubble {
  background: #fff;
  color: #333;
  border: 1px solid #f0f0f0;
  border-bottom-left-radius: 4px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.bubble.streaming {
  border-color: #e0d4f5;
}

.stream-cursor {
  display: inline-block;
  animation: blink 0.8s infinite;
  color: #764ba2;
  font-weight: bold;
  margin-left: 1px;
}

@keyframes blink {
  0%, 50% { opacity: 1; }
  51%, 100% { opacity: 0; }
}

.user-text {
  color: #fff;
  white-space: pre-wrap;
}

.markdown-body {
  color: #333;
}

.markdown-body :deep(.code-block) {
  background: #1e1e2e;
  color: #a6e3a1;
  padding: 12px 16px;
  border-radius: 8px;
  overflow-x: auto;
  margin: 8px 0;
  font-size: 13px;
  line-height: 1.5;
}

.markdown-body :deep(.inline-code) {
  background: #f0f0f0;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 13px;
  font-family: monospace;
}

.markdown-body :deep(a) {
  color: #667eea;
  text-decoration: none;
}

.markdown-body :deep(a:hover) {
  text-decoration: underline;
}

.markdown-body :deep(strong) {
  color: #1a1a2e;
  font-weight: 600;
}

.plan-link-area {
  margin-top: 8px;
}

.view-plan-btn {
  border-radius: 12px;
  font-size: 13px;
  height: 32px;
  background: linear-gradient(135deg, #52c41a, #73d13d);
  border: none;
  box-shadow: 0 2px 8px rgba(82, 196, 26, 0.25);
}
</style>
