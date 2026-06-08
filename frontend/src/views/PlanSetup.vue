<template>
  <div class="plan-setup-container">
    <!-- 背景 -->
    <div class="bg-gradient"></div>

    <div class="setup-card-wrapper">
      <a-card class="setup-card" :bordered="false">
        <!-- 标题 -->
        <div class="card-header">
          <span class="back-btn" @click="goBack">← 返回</span>
          <h2>🗺️ 旅行规划设置</h2>
          <p>设置您的旅行偏好，AI 将为您定制专属行程</p>
        </div>

        <!-- 目的地与日期 -->
        <div class="section">
          <div class="section-title">📍 目的地与日期</div>
          <a-row :gutter="16">
            <a-col :span="8">
              <label class="field-label">目的地城市</label>
              <a-input
                v-model:value="form.destination"
                placeholder="输入城市名称"
                size="large"
                class="styled-input"
              />
            </a-col>
            <a-col :span="6">
              <label class="field-label">开始日期</label>
              <a-date-picker
                v-model:value="startDate"
                size="large"
                class="styled-input"
                style="width: 100%"
                placeholder="选择日期"
              />
            </a-col>
            <a-col :span="6">
              <label class="field-label">结束日期</label>
              <a-date-picker
                v-model:value="endDate"
                size="large"
                class="styled-input"
                style="width: 100%"
                placeholder="选择日期"
                :disabled="!startDate"
              />
            </a-col>
            <a-col :span="4">
              <label class="field-label">旅行天数</label>
              <div class="days-display">
                <span class="days-num">{{ travelDays }}</span>
                <span class="days-label">天</span>
              </div>
            </a-col>
          </a-row>
        </div>

        <!-- 交通与住宿 -->
        <div class="section">
          <div class="section-title">🚗 交通与住宿</div>
          <a-row :gutter="16">
            <a-col :span="12">
              <label class="field-label">交通方式</label>
              <div class="card-select">
                <div
                  v-for="opt in transportOptions"
                  :key="opt.value"
                  class="select-card"
                  :class="{ active: form.transportation === opt.value }"
                  @click="form.transportation = opt.value"
                >
                  <span class="card-emoji">{{ opt.emoji }}</span>
                  <span class="card-label">{{ opt.label }}</span>
                </div>
              </div>
            </a-col>
            <a-col :span="12">
              <label class="field-label">住宿偏好</label>
              <div class="card-select">
                <div
                  v-for="opt in accommodationOptions"
                  :key="opt.value"
                  class="select-card"
                  :class="{ active: form.accommodation === opt.value }"
                  @click="form.accommodation = opt.value"
                >
                  <span class="card-emoji">{{ opt.emoji }}</span>
                  <span class="card-label">{{ opt.label }}</span>
                </div>
              </div>
            </a-col>
          </a-row>
        </div>

        <!-- 旅行偏好 -->
        <div class="section">
          <div class="section-title">🎯 旅行偏好</div>
          <div class="pref-cards">
            <div
              v-for="opt in preferenceOptions"
              :key="opt.value"
              class="pref-card"
              :class="{ active: form.preferences.includes(opt.value) }"
              @click="togglePreference(opt.value)"
            >
              <span class="pref-emoji">{{ opt.emoji }}</span>
              <span class="pref-name">{{ opt.label }}</span>
              <span class="pref-check" v-if="form.preferences.includes(opt.value)">✓</span>
            </div>
          </div>
        </div>

        <!-- 额外需求 -->
        <div class="section">
          <div class="section-title">💬 额外需求</div>
          <a-textarea
            v-model:value="form.extra_notes"
            placeholder="例如：对海鲜过敏、有老人小孩同行、需要无障碍设施..."
            :rows="3"
            size="large"
            class="styled-textarea"
          />
        </div>

        <!-- 确定按钮 -->
        <div class="submit-area">
          <a-button
            type="primary"
            size="large"
            class="submit-btn"
            :disabled="!isValid"
            @click="handleSubmit"
          >
            确定并返回对话
          </a-button>
        </div>
      </a-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { message } from 'ant-design-vue'
import { saveTripSettings } from '@/services/api'
import type { Dayjs } from 'dayjs'

const router = useRouter()
const route = useRoute()

const conversationId = computed(() => route.query.conversation_id as string || '')

const startDate = ref<Dayjs | null>(null)
const endDate = ref<Dayjs | null>(null)

const form = reactive({
  destination: '',
  transportation: '公共交通',
  accommodation: '舒适型酒店',
  preferences: [] as string[],
  extra_notes: '',
})

const transportOptions = [
  { emoji: '🚇', label: '公共交通', value: '公共交通' },
  { emoji: '🚗', label: '自驾', value: '自驾' },
  { emoji: '🚶', label: '步行', value: '步行' },
  { emoji: '🔀', label: '混合', value: '混合' },
]

const accommodationOptions = [
  { emoji: '💰', label: '经济型酒店', value: '经济型酒店' },
  { emoji: '🏨', label: '舒适型酒店', value: '舒适型酒店' },
  { emoji: '⭐', label: '豪华酒店', value: '豪华酒店' },
  { emoji: '🏡', label: '民宿', value: '民宿' },
]

const preferenceOptions = [
  { emoji: '🏛️', label: '历史文化', value: '历史文化' },
  { emoji: '🏞️', label: '自然风光', value: '自然风光' },
  { emoji: '🍜', label: '美食探索', value: '美食' },
  { emoji: '🛍️', label: '购物', value: '购物' },
  { emoji: '🎨', label: '艺术', value: '艺术' },
  { emoji: '☕', label: '休闲放松', value: '休闲' },
]

const travelDays = computed(() => {
  if (startDate.value && endDate.value) {
    const days = endDate.value.diff(startDate.value, 'day') + 1
    return days > 0 ? days : 1
  }
  return 1
})

const isValid = computed(() => {
  return form.destination.trim() && startDate.value && endDate.value
})

function togglePreference(value: string) {
  const idx = form.preferences.indexOf(value)
  if (idx >= 0) {
    form.preferences.splice(idx, 1)
  } else {
    form.preferences.push(value)
  }
}

async function handleSubmit() {
  if (!isValid.value) return
  if (!conversationId.value) {
    message.error('会话 ID 缺失，请从聊天页进入')
    return
  }

  try {
    await saveTripSettings(conversationId.value, {
      destination: form.destination.trim(),
      start_date: startDate.value!.format('YYYY-MM-DD'),
      end_date: endDate.value!.format('YYYY-MM-DD'),
      transportation: form.transportation,
      accommodation: form.accommodation,
      preferences: form.preferences,
      extra_notes: form.extra_notes,
    })

    message.success('旅行设置已保存')
    router.push('/?conversation_id=' + conversationId.value)
  } catch (err: any) {
    message.error('保存失败: ' + (err.response?.data?.detail || err.message))
  }
}

function goBack() {
  router.push('/?conversation_id=' + conversationId.value)
}
</script>

<style scoped>
.plan-setup-container {
  min-height: 100vh;
  position: relative;
  padding: 40px 20px;
  background: #f0f2f5;
}

.bg-gradient {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 300px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  z-index: 0;
}

.setup-card-wrapper {
  max-width: 900px;
  margin: 0 auto;
  position: relative;
  z-index: 1;
}

.setup-card {
  border-radius: 20px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.15);
  padding: 8px;
}

.card-header {
  text-align: center;
  padding: 16px 0 24px;
  border-bottom: 1px solid #f0f0f0;
  margin-bottom: 28px;
  position: relative;
}

.back-btn {
  position: absolute;
  left: 0;
  top: 16px;
  font-size: 15px;
  color: #667eea;
  cursor: pointer;
  font-weight: 500;
  transition: color 0.2s;
}

.back-btn:hover {
  color: #764ba2;
}

.card-header h2 {
  font-size: 28px;
  font-weight: 700;
  color: #1a1a2e;
  margin-bottom: 8px;
}

.card-header p {
  font-size: 15px;
  color: #999;
}

.section {
  margin-bottom: 28px;
  padding: 20px;
  background: #fafbfc;
  border-radius: 16px;
  border: 1px solid #f0f0f0;
}

.section-title {
  font-size: 16px;
  font-weight: 600;
  color: #333;
  margin-bottom: 16px;
}

.field-label {
  display: block;
  font-size: 13px;
  font-weight: 500;
  color: #666;
  margin-bottom: 6px;
}

.styled-input {
  border-radius: 10px;
}

.styled-textarea :deep(.ant-input) {
  border-radius: 12px;
  font-size: 15px;
}

.days-display {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 6px 16px;
  background: linear-gradient(135deg, #667eea, #764ba2);
  border-radius: 10px;
  color: #fff;
  height: 40px;
}

.days-num {
  font-size: 22px;
  font-weight: 700;
}

.days-label {
  font-size: 13px;
}

.card-select {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
}

.select-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 14px 8px;
  border-radius: 12px;
  border: 2px solid #e8e8e8;
  cursor: pointer;
  transition: all 0.2s;
  background: #fff;
}

.select-card:hover {
  border-color: #667eea;
  background: #f9f7ff;
}

.select-card.active {
  border-color: #667eea;
  background: linear-gradient(135deg, rgba(102, 126, 234, 0.08), rgba(118, 75, 162, 0.08));
  box-shadow: 0 2px 8px rgba(102, 126, 234, 0.15);
}

.card-emoji {
  font-size: 24px;
}

.card-label {
  font-size: 12px;
  color: #666;
  font-weight: 500;
}

.select-card.active .card-label {
  color: #667eea;
  font-weight: 600;
}

.pref-cards {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.pref-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
  border-radius: 12px;
  border: 2px solid #e8e8e8;
  cursor: pointer;
  transition: all 0.2s;
  background: #fff;
  position: relative;
}

.pref-card:hover {
  border-color: #667eea;
  background: #f9f7ff;
}

.pref-card.active {
  border-color: #667eea;
  background: linear-gradient(135deg, rgba(102, 126, 234, 0.08), rgba(118, 75, 162, 0.08));
}

.pref-emoji {
  font-size: 24px;
}

.pref-name {
  font-size: 14px;
  font-weight: 500;
  color: #333;
  flex: 1;
}

.pref-check {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #667eea;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: bold;
}

.submit-area {
  text-align: center;
  padding: 8px 0 16px;
}

.submit-btn {
  height: 52px;
  border-radius: 26px;
  padding: 0 48px;
  font-size: 17px;
  font-weight: 600;
  background: linear-gradient(135deg, #667eea, #764ba2);
  border: none;
  box-shadow: 0 8px 24px rgba(102, 126, 234, 0.35);
  transition: all 0.3s;
}

.submit-btn:not(:disabled):hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 32px rgba(102, 126, 234, 0.45);
}

.submit-btn:disabled {
  background: #d9d9d9;
  box-shadow: none;
}
</style>
