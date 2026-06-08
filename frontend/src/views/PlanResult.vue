<template>
  <div class="plan-result">
    <!-- 顶部导航 -->
    <div class="result-header">
      <a-button class="back-btn" @click="goBack">← 返回聊天</a-button>
      <span class="header-title" v-if="tripPlan">{{ tripPlan.city }}旅行计划</span>
      <div class="header-spacer"></div>
    </div>

    <div v-if="tripPlan" class="result-content">
      <!-- 侧边导航 -->
      <div class="side-nav">
        <a-menu mode="inline" :selected-keys="[activeSection]" @click="scrollToSection">
          <a-menu-item key="overview">📋 行程概览</a-menu-item>
          <a-menu-item key="budget" v-if="tripPlan.budget">💰 预算明细</a-menu-item>
          <a-menu-item key="map">📍 景点地图</a-menu-item>
          <a-menu-item key="days">📅 每日行程</a-menu-item>
          <a-menu-item key="weather" v-if="tripPlan.weather_info?.length">🌤️ 天气信息</a-menu-item>
        </a-menu>
      </div>

      <!-- 主内容 -->
      <div class="main-area" ref="mainArea">
        <!-- 概览 -->
        <a-card id="overview" :title="`${tripPlan.city}旅行`" :bordered="false" class="section-card">
          <p><strong>日期:</strong> {{ tripPlan.start_date }} 至 {{ tripPlan.end_date }}</p>
          <p><strong>天数:</strong> {{ tripPlan.days.length }} 天</p>
          <p><strong>建议:</strong> {{ tripPlan.overall_suggestions }}</p>
        </a-card>

        <!-- 预算 -->
        <a-card id="budget" v-if="tripPlan.budget" title="💰 预算明细" :bordered="false" class="section-card">
          <div class="budget-grid">
            <div class="budget-item">
              <div class="budget-label">景点门票</div>
              <div class="budget-value">¥{{ tripPlan.budget.total_attractions }}</div>
            </div>
            <div class="budget-item">
              <div class="budget-label">酒店住宿</div>
              <div class="budget-value">¥{{ tripPlan.budget.total_hotels }}</div>
            </div>
            <div class="budget-item">
              <div class="budget-label">餐饮</div>
              <div class="budget-value">¥{{ tripPlan.budget.total_meals }}</div>
            </div>
            <div class="budget-item">
              <div class="budget-label">交通</div>
              <div class="budget-value">¥{{ tripPlan.budget.total_transportation }}</div>
            </div>
          </div>
          <div class="budget-total">
            <span>预估总费用</span>
            <span class="total-num">¥{{ tripPlan.budget.total }}</span>
          </div>
        </a-card>

        <!-- 地图 -->
        <a-card id="map" title="📍 景点地图" :bordered="false" class="section-card">
          <div id="amap-container" class="map-container"></div>
        </a-card>

        <!-- 每日行程 -->
        <a-card id="days" title="📅 每日行程" :bordered="false" class="section-card">
          <a-collapse v-model:activeKey="activeDays" accordion>
            <a-collapse-panel
              v-for="day in tripPlan.days"
              :key="day.day_index"
              :header="`第${day.day_index + 1}天 — ${day.date} — ${day.description}`"
            >
              <p><strong>交通:</strong> {{ day.transportation }}</p>
              <p><strong>住宿:</strong> {{ day.accommodation }}</p>

              <!-- 景点 -->
              <a-divider>🎯 景点</a-divider>
              <a-row :gutter="[12, 12]">
                <a-col :span="12" v-for="attr in day.attractions" :key="attr.name">
                  <a-card size="small" class="attr-card">
                    <template #title>{{ attr.name }}</template>
                    <p>{{ attr.description }}</p>
                    <p><strong>地址:</strong> {{ attr.address }}</p>
                    <p><strong>游览:</strong> {{ attr.visit_duration }}分钟</p>
                    <p v-if="attr.ticket_price"><strong>门票:</strong> ¥{{ attr.ticket_price }}</p>
                  </a-card>
                </a-col>
              </a-row>

              <!-- 酒店 -->
              <a-divider v-if="day.hotel">🏨 住宿</a-divider>
              <a-descriptions v-if="day.hotel" :column="2" size="small" bordered>
                <a-descriptions-item label="酒店">{{ day.hotel.name }}</a-descriptions-item>
                <a-descriptions-item label="类型">{{ day.hotel.type }}</a-descriptions-item>
                <a-descriptions-item label="价格">{{ day.hotel.price_range }}</a-descriptions-item>
                <a-descriptions-item label="评分">{{ day.hotel.rating }}⭐</a-descriptions-item>
              </a-descriptions>

              <!-- 餐饮 -->
              <a-divider>🍽️ 餐饮</a-divider>
              <a-descriptions :column="1" size="small" bordered>
                <a-descriptions-item v-for="meal in day.meals" :key="meal.type"
                  :label="mealTypeLabel(meal.type)">
                  {{ meal.name }} — ¥{{ meal.estimated_cost }}
                </a-descriptions-item>
              </a-descriptions>
            </a-collapse-panel>
          </a-collapse>
        </a-card>

        <!-- 天气 -->
        <a-card id="weather" v-if="tripPlan.weather_info?.length" title="🌤️ 天气预报" :bordered="false" class="section-card">
          <a-row :gutter="[12, 12]">
            <a-col :span="8" v-for="w in tripPlan.weather_info" :key="w.date">
              <a-card size="small" class="weather-card">
                <div class="weather-date">{{ w.date }}</div>
                <p>白天: {{ w.day_weather }} {{ w.day_temp }}°C</p>
                <p>夜间: {{ w.night_weather }} {{ w.night_temp }}°C</p>
                <p>风力: {{ w.wind_direction }} {{ w.wind_power }}</p>
              </a-card>
            </a-col>
          </a-row>
        </a-card>
      </div>
    </div>

    <!-- 加载/错误状态 -->
    <a-result v-else-if="!loading" status="warning" title="未找到规划结果">
      <template #extra>
        <a-button type="primary" @click="goBack">返回聊天页面</a-button>
      </template>
    </a-result>

    <!-- 加载中 -->
    <div v-else class="loading-container">
      <a-spin size="large" tip="加载规划结果..." />
    </div>

    <!-- 内嵌聊天小窗 -->
    <ChatWidget
      v-if="conversationId"
      :conversation-id="conversationId"
      :plan-id="planId"
      @replan="handleReplan"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import ChatWidget from '@/components/ChatWidget.vue'
import { getPlanResult, replan } from '@/services/api'
import type { TripPlan, TripPlanRecord } from '@/types'
import AMapLoader from '@amap/amap-jsapi-loader'

const props = defineProps<{
  planId: string
}>()

const router = useRouter()

const tripPlan = ref<TripPlan | null>(null)
const planRecord = ref<TripPlanRecord | null>(null)
const conversationId = ref('')
const loading = ref(true)
const activeSection = ref('overview')
const activeDays = ref<number[]>([0])

let map: any = null

onMounted(async () => {
  await loadPlan()
})

async function loadPlan() {
  loading.value = true
  try {
    const res = await getPlanResult(props.planId)
    if (res.success && res.data) {
      planRecord.value = res.data
      tripPlan.value = res.data.plan_json
      conversationId.value = res.data.conversation_id
      await nextTick()
      initMap()
    }
  } catch (err: any) {
    console.error('加载规划结果失败:', err)
    message.error('加载规划结果失败')
  } finally {
    loading.value = false
  }
}

async function handleReplan(newPlanId?: string) {
  message.info('正在重新规划...')
  try {
    // 如果传入了新的 planId，直接加载
    if (newPlanId && newPlanId !== props.planId) {
      // 重新加载新规划
      const res = await getPlanResult(newPlanId)
      if (res.success && res.data) {
        planRecord.value = res.data
        tripPlan.value = res.data.plan_json
        if (map) map.destroy()
        await nextTick()
        initMap()
        message.success('重新规划完成！')
      }
      return
    }

    // 否则触发 replan API
    const res = await replan(props.planId, conversationId.value, '请根据对话中的反馈重新规划')
    if (res.success && res.data) {
      tripPlan.value = res.data
      if (map) map.destroy()
      await nextTick()
      initMap()
      message.success('重新规划完成！')
    }
  } catch (err: any) {
    message.error('重新规划失败: ' + err.message)
  }
}

function scrollToSection({ key }: { key: string }) {
  activeSection.value = key
  const el = document.getElementById(key)
  el?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function mealTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    breakfast: '早餐', lunch: '午餐', dinner: '晚餐', snack: '小吃',
  }
  return labels[type] || type
}

function goBack() {
  router.push('/')
}

// ── 地图初始化（复用现有逻辑）──

async function initMap() {
  if (!tripPlan.value) return

  try {
    const AMap = await AMapLoader.load({
      key: import.meta.env.VITE_AMAP_WEB_JS_KEY,
      version: '2.0',
      plugins: ['AMap.Marker', 'AMap.Polyline', 'AMap.InfoWindow'],
    })

    map = new AMap.Map('amap-container', {
      zoom: 12,
      center: [116.397128, 39.916527],
      viewMode: '3D',
    })

    // 收集所有景点
    const attractions: any[] = []
    tripPlan.value.days.forEach((day, dayIdx) => {
      day.attractions.forEach((attr, attrIdx) => {
        if (attr.location?.longitude && attr.location?.latitude) {
          attractions.push({ ...attr, dayIdx, attrIdx })
        }
      })
    })

    // 添加标记
    const markers = attractions.map((attr, idx) => {
      const marker = new AMap.Marker({
        position: [attr.location.longitude, attr.location.latitude],
        title: attr.name,
        label: {
          content: `<div style="background:#4CAF50;color:#fff;padding:4px 8px;border-radius:4px;font-size:12px">${idx + 1}</div>`,
          offset: new AMap.Pixel(0, -30),
        },
      })

      const infoWindow = new AMap.InfoWindow({
        content: `<div style="padding:10px">
          <h4>${attr.name}</h4>
          <p>地址: ${attr.address}</p>
          <p>时长: ${attr.visit_duration}分钟</p>
          <p>第${attr.dayIdx + 1}天</p>
        </div>`,
      })

      marker.on('click', () => infoWindow.open(map, marker.getPosition()))
      return marker
    })

    map.add(markers)
    if (attractions.length > 0) {
      map.setFitView(markers)
    }
  } catch (err) {
    console.error('地图加载失败:', err)
  }
}
</script>

<style scoped>
.plan-result {
  min-height: 100vh;
  background: #f0f2f5;
}

.result-header {
  display: flex;
  align-items: center;
  padding: 14px 24px;
  background: #fff;
  border-bottom: 1px solid #f0f0f0;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.back-btn {
  font-weight: 500;
}

.header-title {
  flex: 1;
  text-align: center;
  font-size: 18px;
  font-weight: 600;
  color: #1a1a2e;
}

.header-spacer {
  width: 100px;
}

.result-content {
  display: flex;
  max-width: 1400px;
  margin: 0 auto;
  padding: 24px;
  gap: 24px;
}

.side-nav {
  width: 200px;
  flex-shrink: 0;
}

.side-nav :deep(.ant-menu) {
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
}

.main-area {
  flex: 1;
  min-width: 0;
}

.section-card {
  border-radius: 14px;
  margin-bottom: 20px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}

.section-card :deep(.ant-card-head) {
  border-radius: 14px 14px 0 0;
  background: linear-gradient(135deg, #667eea, #764ba2);
}

.section-card :deep(.ant-card-head-title) {
  color: #fff !important;
  font-weight: 600;
}

.budget-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.budget-item {
  text-align: center;
  padding: 12px;
  background: #f8f9fb;
  border-radius: 10px;
}

.budget-label {
  font-size: 12px;
  color: #888;
  margin-bottom: 6px;
}

.budget-value {
  font-size: 18px;
  font-weight: 700;
  color: #667eea;
}

.budget-total {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  background: linear-gradient(135deg, #667eea, #764ba2);
  border-radius: 10px;
  color: #fff;
  font-weight: 600;
}

.total-num {
  font-size: 24px;
  font-weight: 700;
}

.map-container {
  width: 100%;
  height: 450px;
  border-radius: 8px;
}

.attr-card {
  border-radius: 10px;
}

.weather-card {
  text-align: center;
  background: linear-gradient(135deg, #e0f7fa, #b2ebf2);
  border: none;
}

.weather-date {
  font-weight: 700;
  color: #00796b;
  margin-bottom: 8px;
}

.loading-container {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 400px;
}
</style>
