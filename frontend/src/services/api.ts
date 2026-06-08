import axios from 'axios'
import type {
  Conversation, Message, TripSettings, TripPlanRecord,
  TripFormData, TripPlanResponse, ApiResponse,
} from '@/types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 请求拦截器
apiClient.interceptors.request.use(
  (config) => {
    console.log('发送请求:', config.method?.toUpperCase(), config.url)
    return config
  },
  (error) => {
    console.error('请求错误:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
apiClient.interceptors.response.use(
  (response) => {
    console.log('收到响应:', response.status, response.config.url)
    return response
  },
  (error) => {
    console.error('响应错误:', error.response?.status, error.message)
    return Promise.reject(error)
  }
)

// ============ 会话 API ============

/** 获取会话列表 */
export async function getConversations(): Promise<ApiResponse<Conversation[]>> {
  const { data } = await apiClient.get('/api/conversations')
  return data
}

/** 创建新会话 */
export async function createConversation(title?: string): Promise<ApiResponse<Conversation>> {
  const { data } = await apiClient.post('/api/conversations', { title: title || '新会话' })
  return data
}

/** 删除会话 */
export async function deleteConversation(id: string): Promise<ApiResponse> {
  const { data } = await apiClient.delete(`/api/conversations/${id}`)
  return data
}

// ============ 消息 API ============

/** 获取会话消息列表 */
export async function getMessages(conversationId: string, limit = 100, beforeId?: string): Promise<ApiResponse<Message[]>> {
  const params: any = { limit }
  if (beforeId) params.before_id = beforeId
  const { data } = await apiClient.get(`/api/conversations/${conversationId}/messages`, { params })
  return data
}

// ============ 聊天 API (SSE) ============

/** 创建 SSE 流式聊天连接 */
export function createChatStream(
  conversationId: string,
  message: string,
  onToken: (token: string) => void,
  onDone: (messageId: string) => void,
  onPlanReady: (planId: string) => void,
  onError: (error: string) => void,
): AbortController {
  const controller = new AbortController()

  const url = `${API_BASE_URL}/api/chat/${conversationId}`
  fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, stream: true }),
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        const errText = await response.text()
        onError(`HTTP ${response.status}: ${errText}`)
        return
      }

      const reader = response.body?.getReader()
      if (!reader) {
        onError('无法读取响应流')
        return
      }

      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const event = JSON.parse(line.slice(6))
              switch (event.type) {
                case 'token':
                  onToken(event.content)
                  break
                case 'done':
                  onDone(event.message_id)
                  break
                case 'plan_ready':
                  onPlanReady(event.plan_id)
                  break
                case 'error':
                  onError(event.content)
                  break
              }
            } catch {
              // 忽略解析错误
            }
          }
        }
      }
    })
    .catch((err) => {
      if (err.name !== 'AbortError') {
        onError(err.message || '网络错误')
      }
    })

  return controller
}

// ============ 旅行设置 API ============

/** 保存旅行设置 */
export async function saveTripSettings(conversationId: string, settings: TripSettings): Promise<ApiResponse<TripSettings>> {
  const { data } = await apiClient.post(`/api/trip/settings/${conversationId}`, settings)
  return data
}

/** 获取旅行设置 */
export async function getTripSettings(conversationId: string): Promise<ApiResponse<TripSettings>> {
  const { data } = await apiClient.get(`/api/trip/settings/${conversationId}`)
  return data
}

// ============ 旅行规划 API ============

/** 获取规划结果列表 */
export async function getPlanResults(conversationId: string): Promise<ApiResponse<TripPlanRecord[]>> {
  const { data } = await apiClient.get(`/api/trip/results/${conversationId}`)
  return data
}

/** 获取单个规划结果 */
export async function getPlanResult(planId: string): Promise<ApiResponse<TripPlanRecord>> {
  const { data } = await apiClient.get(`/api/trip/result/${planId}`)
  return data
}

/** 触发重新规划 */
export async function replan(planId: string, conversationId: string, feedback: string): Promise<TripPlanResponse> {
  const { data } = await apiClient.put(`/api/trip/replan/${planId}`, {
    plan_id: planId,
    conversation_id: conversationId,
    feedback,
  })
  return data
}

// ============ 旧版兼容 API ============

/** 生成旅行计划（旧版兼容） */
export async function generateTripPlan(formData: TripFormData): Promise<TripPlanResponse> {
  try {
    const response = await apiClient.post<TripPlanResponse>('/api/trip/plan', formData)
    return response.data
  } catch (error: any) {
    throw new Error(error.response?.data?.detail || error.message || '生成旅行计划失败')
  }
}

/** 健康检查 */
export async function healthCheck(): Promise<any> {
  try {
    const response = await apiClient.get('/health')
    return response.data
  } catch (error: any) {
    throw new Error(error.message || '健康检查失败')
  }
}

export default apiClient
