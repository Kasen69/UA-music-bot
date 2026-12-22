export type PostStatus = 'draft' | 'reviewed' | 'approved' | 'published'

export type PostSource = 'youtube' | 'song_text' | 'image'

export type LogLevel = 'info' | 'success' | 'warning' | 'error'

export type LogCategory = 'post' | 'ai' | 'telegram' | 'audio' | 'system'

export interface PostItem {
  id: string
  title: string
  content: string
  hashtags: string[]
  source_type: PostSource
  source_ref: string
  status: PostStatus
  created_at: string
  updated_at: string
  review_notes: string | null
  metadata: Record<string, unknown>
}

export interface PostCreatePayload {
  title: string
  content: string
  hashtags: string[]
  source_type: PostSource
  source_ref: string
  status: PostStatus
}

export interface PostUpdatePayload {
  title?: string
  content?: string
  hashtags?: string[]
  status?: PostStatus
  review_notes?: string | null
}

export interface TelegramStatus {
  bot_configured: boolean
  channel_username: string
  manager_id: number
  connected: boolean
  bot_username: string | null
  bot_name: string | null
  error: string | null
}

export interface PostPublishResponse {
  message: string
  post: PostItem
  telegram_message_id: number
  telegram_message_ids?: number[]
  chat_id: string
  target: 'channel' | 'manager'
  has_image?: boolean
  has_audio?: boolean
}

export interface TelegramSyncResponse {
  checked: number
  reverted_count: number
  reverted_ids: string[]
  posts: PostItem[]
}

export interface LogEntry {
  id: string
  timestamp: string
  user: string
  level: LogLevel
  category: LogCategory
  action: string
  message: string
  post_id: string | null
  details: Record<string, unknown>
}
