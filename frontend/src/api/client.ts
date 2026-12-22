import type {
  LogCategory,
  LogEntry,
  LogLevel,
  PostCreatePayload,
  PostItem,
  PostPublishResponse,
  PostStatus,
  PostUpdatePayload,
  TelegramStatus,
  TelegramSyncResponse,
} from '../types/post'

const API_BASE_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')
const ACTOR_STORAGE_KEY = 'ua_music_actor'

export function getActorName(): string {
  try {
    const saved = window.localStorage.getItem(ACTOR_STORAGE_KEY)
    return saved?.trim() || 'Web Admin'
  } catch {
    return 'Web Admin'
  }
}

export function setActorName(name: string): void {
  try {
    const cleaned = name.trim()
    if (cleaned) {
      window.localStorage.setItem(ACTOR_STORAGE_KEY, cleaned)
    } else {
      window.localStorage.removeItem(ACTOR_STORAGE_KEY)
    }
  } catch {
    // ignore storage errors
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers)
  if (!headers.has('X-User')) {
    headers.set('X-User', getActorName())
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
  })
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const body = await response.json()
      if (body && typeof body.detail === 'string') {
        detail = body.detail
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail)
  }
  return response.json() as Promise<T>
}

export function getApiBaseUrl(): string {
  return API_BASE_URL
}

export function getPostAudioUrl(postId: string, cacheBust?: string): string {
  const base = `${API_BASE_URL}/api/v1/posts/${encodeURIComponent(postId)}/audio`
  return cacheBust ? `${base}?v=${encodeURIComponent(cacheBust)}` : base
}

export function getPostImageUrl(postId: string, cacheBust?: string): string {
  const base = `${API_BASE_URL}/api/v1/posts/${encodeURIComponent(postId)}/image`
  return cacheBust ? `${base}?v=${encodeURIComponent(cacheBust)}` : base
}

export async function fetchHealth(): Promise<{ status: string; service: string; version: string }> {
  return request('/health')
}

export async function fetchPosts(status?: PostStatus): Promise<PostItem[]> {
  const query = status ? `?status=${encodeURIComponent(status)}` : ''
  return request<PostItem[]>(`/api/v1/posts${query}`)
}

export async function syncTelegramPosts(): Promise<TelegramSyncResponse> {
  return request<TelegramSyncResponse>('/api/v1/posts/sync-telegram', {
    method: 'POST',
  })
}

export async function createPost(payload: PostCreatePayload): Promise<PostItem> {
  return request<PostItem>('/api/v1/posts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function generateSongPost(
  query: string,
  customInstructions?: string,
): Promise<PostItem> {
  return request<PostItem>('/api/v1/posts/generate/song', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      custom_instructions: customInstructions?.trim() || null,
    }),
  })
}

export async function generateImagePost(
  file: File,
  customInstructions?: string,
): Promise<PostItem> {
  const formData = new FormData()
  formData.append('file', file)
  if (customInstructions?.trim()) {
    formData.append('custom_instructions', customInstructions.trim())
  }
  return request<PostItem>('/api/v1/posts/generate/image', {
    method: 'POST',
    body: formData,
  })
}

export async function updatePost(postId: string, payload: PostUpdatePayload): Promise<PostItem> {
  return request<PostItem>(`/api/v1/posts/${encodeURIComponent(postId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function approvePost(postId: string, notes?: string): Promise<PostItem> {
  return request<PostItem>(`/api/v1/posts/${encodeURIComponent(postId)}/approve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ notes: notes?.trim() || null }),
  })
}

export async function uploadPostAudio(postId: string, file: File): Promise<PostItem> {
  const formData = new FormData()
  formData.append('file', file)
  return request<PostItem>(`/api/v1/posts/${encodeURIComponent(postId)}/audio`, {
    method: 'POST',
    body: formData,
  })
}

export async function deletePostAudio(postId: string): Promise<PostItem> {
  return request<PostItem>(`/api/v1/posts/${encodeURIComponent(postId)}/audio`, {
    method: 'DELETE',
  })
}

export async function uploadPostImage(postId: string, file: File): Promise<PostItem> {
  const formData = new FormData()
  formData.append('file', file)
  return request<PostItem>(`/api/v1/posts/${encodeURIComponent(postId)}/image`, {
    method: 'POST',
    body: formData,
  })
}

export async function deletePostImage(postId: string): Promise<PostItem> {
  return request<PostItem>(`/api/v1/posts/${encodeURIComponent(postId)}/image`, {
    method: 'DELETE',
  })
}

export async function publishPost(
  postId: string,
  target: 'channel' | 'manager' = 'channel',
  chatId?: string | number,
): Promise<PostPublishResponse> {
  return request<PostPublishResponse>(`/api/v1/posts/${encodeURIComponent(postId)}/publish`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      target,
      chat_id: chatId ?? null,
    }),
  })
}

export async function deletePost(postId: string): Promise<{ message: string; id: string }> {
  return request<{ message: string; id: string }>(`/api/v1/posts/${encodeURIComponent(postId)}`, {
    method: 'DELETE',
  })
}

export async function fetchTelegramStatus(): Promise<TelegramStatus> {
  return request<TelegramStatus>('/api/v1/telegram/status')
}

export async function fetchLogs(params?: {
  level?: LogLevel
  category?: LogCategory
  user?: string
  search?: string
  limit?: number
}): Promise<LogEntry[]> {
  const query = new URLSearchParams()
  if (params?.level) query.set('level', params.level)
  if (params?.category) query.set('category', params.category)
  if (params?.user) query.set('user', params.user)
  if (params?.search) query.set('search', params.search)
  if (params?.limit) query.set('limit', String(params.limit))
  const qs = query.toString()
  return request<LogEntry[]>(`/api/v1/logs${qs ? `?${qs}` : ''}`)
}

export async function clearLogs(): Promise<{ message: string; cleared: number }> {
  return request<{ message: string; cleared: number }>('/api/v1/logs', {
    method: 'DELETE',
  })
}
