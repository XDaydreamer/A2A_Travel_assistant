<template>
  <div class="chat-input-area">
    <div class="input-wrapper">
      <a-textarea
        v-model:value="inputText"
        :auto-size="{ minRows: 1, maxRows: 4 }"
        placeholder="输入您的问题，Enter 发送，Shift+Enter 换行..."
        :disabled="disabled"
        class="chat-textarea"
        @pressEnter="handleEnter"
      />
      <div class="input-actions">
        <span class="char-hint" v-if="inputText.length > 200">
          {{ inputText.length }}
        </span>
        <a-button
          v-if="!isStreaming"
          type="primary"
          class="send-btn"
          :disabled="!inputText.trim() || disabled"
          @click="send"
        >
          <span>↑</span>
        </a-button>
        <a-button
          v-else
          class="stop-btn"
          danger
          @click="$emit('stop')"
        >
          <span>■</span>
        </a-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

const props = defineProps<{
  disabled?: boolean
  isStreaming?: boolean
}>()

const emit = defineEmits<{
  send: [text: string]
  stop: []
}>()

const inputText = ref('')

function handleEnter(e: KeyboardEvent) {
  if (!e.shiftKey) {
    e.preventDefault()
    send()
  }
}

function send() {
  const text = inputText.value.trim()
  if (!text || props.disabled) return
  emit('send', text)
  inputText.value = ''
}
</script>

<style scoped>
.chat-input-area {
  padding: 16px 24px 20px;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(10px);
  border-top: 1px solid #f0f0f0;
}

.input-wrapper {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  background: #f8f9fb;
  border-radius: 16px;
  padding: 8px 12px;
  border: 2px solid transparent;
  transition: border-color 0.3s;
}

.input-wrapper:focus-within {
  border-color: #667eea;
  background: #fff;
}

.chat-textarea {
  flex: 1;
  border: none !important;
  background: transparent !important;
  box-shadow: none !important;
  font-size: 15px;
  resize: none;
  padding: 4px 0;
}

.chat-textarea :deep(.ant-input) {
  border: none !important;
  background: transparent !important;
  box-shadow: none !important;
  padding: 4px 8px;
}

.input-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.char-hint {
  font-size: 11px;
  color: #ccc;
}

.send-btn {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  background: linear-gradient(135deg, #667eea, #764ba2);
  border: none;
  box-shadow: 0 2px 8px rgba(102, 126, 234, 0.3);
  transition: all 0.2s;
}

.send-btn:not(:disabled):hover {
  transform: scale(1.05);
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
}

.send-btn:disabled {
  background: #d9d9d9;
  box-shadow: none;
  color: #999 !important;
}

.stop-btn {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
}
</style>
