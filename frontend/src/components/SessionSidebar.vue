<template>
  <div class="sidebar" :class="{ collapsed }">
    <!-- 折叠按钮 -->
    <div class="sidebar-toggle" @click="$emit('toggle')">
      <span>{{ collapsed ? '▶' : '◀' }}</span>
    </div>

    <!-- 新建会话按钮 -->
    <div class="sidebar-header" v-if="!collapsed">
      <a-button class="new-chat-btn" block @click="$emit('create')">
        <span class="btn-icon">+</span>
        <span>新建会话</span>
      </a-button>
    </div>
    <div class="sidebar-header collapsed-header" v-else>
      <a-button class="new-chat-btn-icon" @click="$emit('create')">
        <span>+</span>
      </a-button>
    </div>

    <!-- 会话列表 -->
    <div class="conversation-list" v-if="!collapsed">
      <div
        v-for="conv in conversations"
        :key="conv.id"
        class="conv-item"
        :class="{ active: conv.id === activeId }"
        @click="$emit('select', conv.id)"
      >
        <div class="conv-content">
          <div class="conv-icon">💬</div>
          <div class="conv-info">
            <div class="conv-title">{{ conv.title }}</div>
            <div class="conv-time">{{ formatTime(conv.updated_at) }}</div>
          </div>
        </div>
        <a-popconfirm
          title="确定删除此会话？"
          ok-text="删除"
          cancel-text="取消"
          @confirm="$emit('delete', conv.id)"
        >
          <a-button class="conv-delete" type="text" size="small" @click.stop>
            <span class="delete-icon">×</span>
          </a-button>
        </a-popconfirm>
      </div>

      <a-empty
        v-if="conversations.length === 0"
        description="暂无会话"
        :image-style="{ height: '40px' }"
      />
    </div>

    <!-- 折叠状态下的会话图标 -->
    <div class="conv-icons" v-else>
      <div
        v-for="conv in conversations"
        :key="conv.id"
        class="conv-icon-item"
        :class="{ active: conv.id === activeId }"
        @click="$emit('select', conv.id)"
        :title="conv.title"
      >
        💬
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { Conversation } from '@/types'

defineProps<{
  conversations: Conversation[]
  activeId: string
  collapsed: boolean
}>()

defineEmits<{
  select: [id: string]
  create: []
  delete: [id: string]
  toggle: []
}>()

function formatTime(dateStr: string): string {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  const now = new Date()
  const diff = now.getTime() - d.getTime()

  if (diff < 3600000) return '刚刚'
  if (diff < 86400000) return `${Math.floor(diff / 3600000)}小时前`
  if (diff < 604800000) return `${Math.floor(diff / 86400000)}天前`

  return `${d.getMonth() + 1}/${d.getDate()}`
}
</script>

<style scoped>
.sidebar {
  width: 280px;
  min-width: 280px;
  height: 100vh;
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-right: 1px solid rgba(0, 0, 0, 0.06);
  display: flex;
  flex-direction: column;
  position: relative;
  transition: all 0.3s ease;
  z-index: 10;
}

.sidebar.collapsed {
  width: 60px;
  min-width: 60px;
}

.sidebar-toggle {
  position: absolute;
  top: 12px;
  right: -14px;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #fff;
  border: 1px solid #e8e8e8;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  font-size: 10px;
  color: #999;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
  z-index: 20;
  transition: all 0.2s;
}

.sidebar-toggle:hover {
  background: #667eea;
  color: #fff;
  border-color: #667eea;
}

.sidebar-header {
  padding: 20px 16px 12px;
}

.collapsed-header {
  padding: 20px 8px 12px;
}

.new-chat-btn {
  height: 44px;
  border-radius: 22px;
  font-size: 15px;
  font-weight: 600;
  background: linear-gradient(135deg, #667eea, #764ba2);
  border: none;
  color: #fff !important;
  box-shadow: 0 4px 16px rgba(102, 126, 234, 0.25);
  transition: all 0.3s;
}

.new-chat-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 20px rgba(102, 126, 234, 0.35);
}

.btn-icon {
  margin-right: 6px;
  font-size: 18px;
  font-weight: 300;
}

.new-chat-btn-icon {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  font-size: 22px;
  font-weight: 300;
  background: linear-gradient(135deg, #667eea, #764ba2);
  border: none;
  color: #fff !important;
  display: flex;
  align-items: center;
  justify-content: center;
}

.conversation-list {
  flex: 1;
  overflow-y: auto;
  padding: 0 8px;
}

.conv-item {
  display: flex;
  align-items: center;
  padding: 12px;
  margin-bottom: 4px;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s;
  position: relative;
}

.conv-item:hover {
  background: rgba(102, 126, 234, 0.06);
}

.conv-item.active {
  background: linear-gradient(135deg, rgba(102, 126, 234, 0.1), rgba(118, 75, 162, 0.1));
  border: 1px solid rgba(102, 126, 234, 0.2);
}

.conv-content {
  display: flex;
  align-items: center;
  flex: 1;
  min-width: 0;
  gap: 10px;
}

.conv-icon {
  font-size: 18px;
  flex-shrink: 0;
}

.conv-info {
  flex: 1;
  min-width: 0;
}

.conv-title {
  font-size: 14px;
  font-weight: 500;
  color: #333;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.conv-time {
  font-size: 12px;
  color: #999;
  margin-top: 2px;
}

.conv-delete {
  opacity: 0;
  transition: opacity 0.2s;
  color: #ff4d4f;
  padding: 4px;
  min-width: 24px;
  height: 24px;
}

.conv-item:hover .conv-delete {
  opacity: 1;
}

.delete-icon {
  font-size: 17px;
  line-height: 1;
}

.conv-icons {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 8px 0;
  gap: 8px;
  overflow-y: auto;
}

.conv-icon-item {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  font-size: 18px;
  transition: all 0.2s;
}

.conv-icon-item:hover {
  background: rgba(102, 126, 234, 0.1);
}

.conv-icon-item.active {
  background: rgba(102, 126, 234, 0.15);
}
</style>
