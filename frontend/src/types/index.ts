// ============ 通用类型 ============

export interface ApiResponse<T = any> {
  success: boolean
  message?: string
  data?: T
}

// ============ 会话类型 ============

export interface Conversation {
  id: string
  title: string
  status: 'active' | 'archived'
  created_at: string
  updated_at: string
}

// ============ 消息类型 ============

export interface Message {
  id: string
  conversation_id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  metadata?: Record<string, any>
  created_at: string
}

// ============ 旅行设置类型 ============

export interface TripSettings {
  id?: string
  conversation_id?: string
  destination: string
  start_date: string
  end_date: string
  transportation: string
  accommodation: string
  preferences: string[]
  extra_notes: string
}

// ============ 旅行规划结果类型（保留兼容旧版）============

export interface Location {
  longitude: number
  latitude: number
}

export interface Attraction {
  name: string
  address: string
  location: Location
  visit_duration: number
  description: string
  category?: string
  rating?: number
  image_url?: string
  ticket_price?: number
  photos?: string[]
  poi_id?: string
}

export interface Meal {
  type: 'breakfast' | 'lunch' | 'dinner' | 'snack'
  name: string
  address?: string
  location?: Location
  description?: string
  estimated_cost?: number
}

export interface Hotel {
  name: string
  address: string
  location?: Location
  price_range: string
  rating: string
  distance: string
  type: string
  estimated_cost?: number
}

export interface Budget {
  total_attractions: number
  total_hotels: number
  total_meals: number
  total_transportation: number
  total: number
}

export interface DayPlan {
  date: string
  day_index: number
  description: string
  transportation: string
  accommodation: string
  hotel?: Hotel
  attractions: Attraction[]
  meals: Meal[]
}

export interface WeatherInfo {
  date: string
  day_weather: string
  night_weather: string
  day_temp: number
  night_temp: number
  wind_direction: string
  wind_power: string
}

export interface TripPlan {
  city: string
  start_date: string
  end_date: string
  days: DayPlan[]
  weather_info: WeatherInfo[]
  overall_suggestions: string
  budget?: Budget
}

export interface TripPlanRecord {
  id: string
  conversation_id: string
  plan_json: TripPlan
  status: 'draft' | 'final' | 'archived'
  version: number
  created_at: string
  updated_at: string
}

// ============ 旧版兼容 ============

export interface TripFormData {
  city: string
  start_date: string
  end_date: string
  travel_days: number
  transportation: string
  accommodation: string
  preferences: string[]
  free_text_input: string
}

export interface TripPlanResponse {
  success: boolean
  message: string
  data?: TripPlan
}

// ============ SSE 事件类型 ============

export interface SSETokenEvent {
  type: 'token'
  content: string
}

export interface SSEDoneEvent {
  type: 'done'
  message_id: string
}

export interface SSEPlanReadyEvent {
  type: 'plan_ready'
  plan_id: string
}

export interface SSEErrorEvent {
  type: 'error'
  content: string
}

export type SSEEvent = SSETokenEvent | SSEDoneEvent | SSEPlanReadyEvent | SSEErrorEvent
