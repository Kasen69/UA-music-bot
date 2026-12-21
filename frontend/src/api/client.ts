import type {
  PostCreatePayload,
  PostItem,
  PostPublishResponse,
  PostStatus,
  PostUpdatePayload,
  TelegramStatus,
} from '../types/post'

const API_BASE_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init)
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

export async function fetchHealth(): Promise<{ status: string; service: string; version: string }> {
  return request('/health')
}

export async function fetchPosts(status?: PostStatus): Promise<PostItem[]> {
  const query = status ? `?status=${encodeURIComponent(status)}` : ''
  return request<PostItem[]>(`/api/v1/posts${query}`)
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
