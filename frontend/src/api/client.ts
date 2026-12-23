import type {
  AutoPublishRunResponse,
  LogCategory,
  LogEntry,
  LogLevel,
  LoginResponse,
  PostCreatePayload,
  PostImageMeta,
  PostItem,
  PostPublishResponse,
  PostStatus,
  PostUpdatePayload,
  TelegramStatus,
  TelegramSyncResponse,
  UserCreatePayload,
  UserPublic,
  UserUpdatePayload,
} from '../types/post'

const API_BASE_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')
const AUTH_TOKEN_KEY = 'ua_music_auth_token'

let unauthorizedHandler: (() => void) | null = null

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler
}

export function getAuthToken(): string | null {
  try {
    const token = window.localStorage.getItem(AUTH_TOKEN_KEY)
    return token?.trim() || null
  } catch {
    return null
  }
}

export function setAuthToken(token: string): void {
  try {
    window.localStorage.setItem(AUTH_TOKEN_KEY, token)
  } catch {
    // ignore storage errors
  }
}

export function clearAuthToken(): void {
  try {
    window.localStorage.removeItem(AUTH_TOKEN_KEY)
  } catch {
    // ignore storage errors
  }
}

async function request<T>(path: string, init?: RequestInit, skipAuthRedirect = false): Promise<T> {
  const headers = new Headers(init?.headers)
  const token = getAuthToken()
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
  })

  if (response.status === 401 && !skipAuthRedirect) {
    clearAuthToken()
    unauthorizedHandler?.()
  }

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

function appendMediaQuery(base: string, cacheBust?: string): string {
  const params = new URLSearchParams()
  const token = getAuthToken()
  if (token) params.set('token', token)
  if (cacheBust) params.set('v', cacheBust)
  const qs = params.toString()
  return qs ? `${base}?${qs}` : base
}

export function getApiBaseUrl(): string {
  return API_BASE_URL
}

export function getPostAudioUrl(postId: string, cacheBust?: string): string {
  return appendMediaQuery(`${API_BASE_URL}/api/v1/posts/${encodeURIComponent(postId)}/audio`, cacheBust)
}

export function getPostImageUrl(postId: string, cacheBust?: string): string {
  return appendMediaQuery(`${API_BASE_URL}/api/v1/posts/${encodeURIComponent(postId)}/image`, cacheBust)
}

export function getPostImageByIdUrl(
  postId: string,
  imageId: string,
  cacheBust?: string,
): string {
  return appendMediaQuery(
    `${API_BASE_URL}/api/v1/posts/${encodeURIComponent(postId)}/images/${encodeURIComponent(imageId)}`,
    cacheBust,
  )
}

export function getPostImagesMeta(post: PostItem | null | undefined): PostImageMeta[] {
  if (!post?.metadata) return []
  const rawList = post.metadata.images
  if (Array.isArray(rawList) && rawList.length > 0) {
    const valid: PostImageMeta[] = []
    for (let i = 0; i < rawList.length; i++) {
      const item = rawList[i] as Record<string, unknown> | null
      if (!item || typeof item !== 'object') continue
      const storedName = typeof item.stored_name === 'string' ? item.stored_name : ''
      if (!storedName.trim()) continue
      valid.push({
        id: typeof item.id === 'string' && item.id ? item.id : `img_${i}`,
        filename: typeof item.filename === 'string' && item.filename ? item.filename : storedName,
        stored_name: storedName,
        size: typeof item.size === 'number' ? item.size : 0,
        content_type:
          typeof item.content_type === 'string' && item.content_type
            ? item.content_type
            : 'image/jpeg',
      })
    }
    if (valid.length > 0) return valid
  }

  const legacyStored = post.metadata.image_stored_name
  if (typeof legacyStored === 'string' && legacyStored.trim()) {
    return [
      {
        id: 'legacy',
        filename:
          typeof post.metadata.image_filename === 'string' && post.metadata.image_filename.trim()
            ? post.metadata.image_filename
            : legacyStored,
        stored_name: legacyStored,
        size: typeof post.metadata.image_size === 'number' ? post.metadata.image_size : 0,
        content_type:
          typeof post.metadata.image_content_type === 'string'
            ? post.metadata.image_content_type
            : 'image/jpeg',
      },
    ]
  }

  return []
}

// --- Health ---

export async function fetchHealth(): Promise<{ status: string; service: string; version: string }> {
  return request('/health', undefined, true)
}

// --- Auth & Team ---

export async function loginUser(login: string, password: string): Promise<LoginResponse> {
  return request<LoginResponse>(
    '/api/v1/auth/login',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ login, password }),
    },
    true,
  )
}

export async function logoutUser(): Promise<{ message: string }> {
  return request<{ message: string }>('/api/v1/auth/logout', { method: 'POST' }, true)
}

export async function fetchCurrentUser(): Promise<UserPublic> {
  return request<UserPublic>('/api/v1/auth/me')
}

export async function changeOwnPassword(
  currentPassword: string,
  newPassword: string,
): Promise<{ message: string }> {
  return request<{ message: string }>('/api/v1/auth/change-password', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
  })
}

export async function fetchTeamUsers(): Promise<UserPublic[]> {
  return request<UserPublic[]>('/api/v1/auth/users')
}

export async function createTeamUser(payload: UserCreatePayload): Promise<UserPublic> {
  return request<UserPublic>('/api/v1/auth/users', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function updateTeamUser(
  userId: number,
  payload: UserUpdatePayload,
): Promise<UserPublic> {
  return request<UserPublic>(`/api/v1/auth/users/${userId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function deleteTeamUser(userId: number): Promise<{ message: string; id: string }> {
  return request<{ message: string; id: string }>(`/api/v1/auth/users/${userId}`, {
    method: 'DELETE',
  })
}

// --- Posts & Media ---

export async function fetchPosts(status?: PostStatus): Promise<PostItem[]> {
  const query = status ? `?status=${encodeURIComponent(status)}` : ''
  return request<PostItem[]>(`/api/v1/posts${query}`)
}

export async function syncTelegramPosts(): Promise<TelegramSyncResponse> {
  return request<TelegramSyncResponse>('/api/v1/posts/sync-telegram', {
    method: 'POST',
  })
}

export async function runScheduledAutoPublish(): Promise<AutoPublishRunResponse> {
  return request<AutoPublishRunResponse>('/api/v1/posts/run-scheduled', {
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

export async function uploadPostImages(postId: string, files: File[]): Promise<PostItem> {
  const formData = new FormData()
  for (const file of files) {
    formData.append('files', file)
  }
  return request<PostItem>(`/api/v1/posts/${encodeURIComponent(postId)}/images`, {
    method: 'POST',
    body: formData,
  })
}

export async function deletePostImage(postId: string): Promise<PostItem> {
  return request<PostItem>(`/api/v1/posts/${encodeURIComponent(postId)}/image`, {
    method: 'DELETE',
  })
}

export async function deletePostImageById(postId: string, imageId: string): Promise<PostItem> {
  return request<PostItem>(
    `/api/v1/posts/${encodeURIComponent(postId)}/images/${encodeURIComponent(imageId)}`,
    {
      method: 'DELETE',
    },
  )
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
