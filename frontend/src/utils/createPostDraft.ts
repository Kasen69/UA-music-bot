import type { PostSource, PostStatus, PostType } from '../types/post'

const CREATE_POST_DRAFT_KEY = 'ua_music_create_post_draft_v1'

export interface CreatePostDraft {
  title: string
  content: string
  hashtags: string[]
  sourceType: PostSource
  sourceRef: string
  status: PostStatus
  postType: PostType
  scheduledDate: string
  scheduledTime: string
  autoPublish: boolean
}

const VALID_SOURCES: PostSource[] = ['song_text', 'youtube', 'image']
const VALID_STATUSES: PostStatus[] = ['draft', 'reviewed', 'approved']
const VALID_POST_TYPES: PostType[] = ['music', 'interactive']

export function defaultCreatePostDraft(): CreatePostDraft {
  return {
    title: '',
    content: '',
    hashtags: ['#UAMusic'],
    sourceType: 'song_text',
    sourceRef: '',
    status: 'draft',
    postType: 'music',
    scheduledDate: '',
    scheduledTime: '18:00',
    autoPublish: false,
  }
}

export function loadCreatePostDraft(): CreatePostDraft {
  const fallback = defaultCreatePostDraft()
  try {
    const raw = window.localStorage.getItem(CREATE_POST_DRAFT_KEY)
    if (!raw) return fallback
    const parsed = JSON.parse(raw) as Partial<CreatePostDraft>
    return {
      title: typeof parsed.title === 'string' ? parsed.title : fallback.title,
      content: typeof parsed.content === 'string' ? parsed.content : fallback.content,
      hashtags:
        Array.isArray(parsed.hashtags) && parsed.hashtags.every((t) => typeof t === 'string')
          ? parsed.hashtags
          : fallback.hashtags,
      sourceType:
        typeof parsed.sourceType === 'string' &&
        VALID_SOURCES.includes(parsed.sourceType as PostSource)
          ? (parsed.sourceType as PostSource)
          : fallback.sourceType,
      sourceRef: typeof parsed.sourceRef === 'string' ? parsed.sourceRef : fallback.sourceRef,
      status:
        typeof parsed.status === 'string' && VALID_STATUSES.includes(parsed.status as PostStatus)
          ? (parsed.status as PostStatus)
          : fallback.status,
      postType:
        typeof parsed.postType === 'string' &&
        VALID_POST_TYPES.includes(parsed.postType as PostType)
          ? (parsed.postType as PostType)
          : fallback.postType,
      scheduledDate:
        typeof parsed.scheduledDate === 'string' ? parsed.scheduledDate : fallback.scheduledDate,
      scheduledTime:
        typeof parsed.scheduledTime === 'string' && parsed.scheduledTime
          ? parsed.scheduledTime
          : fallback.scheduledTime,
      autoPublish:
        typeof parsed.autoPublish === 'boolean' ? parsed.autoPublish : fallback.autoPublish,
    }
  } catch {
    return fallback
  }
}

export function saveCreatePostDraft(draft: CreatePostDraft): void {
  try {
    window.localStorage.setItem(CREATE_POST_DRAFT_KEY, JSON.stringify(draft))
  } catch {
    // ignore localStorage quota/availability errors
  }
}

export function clearCreatePostDraft(): void {
  try {
    window.localStorage.removeItem(CREATE_POST_DRAFT_KEY)
  } catch {
    // ignore storage errors
  }
}

/**
 * In-memory cache for selected File objects so switching tabs inside the SPA
 * keeps attached photos and music file intact alongside localStorage text fields.
 */
export const createPostMediaCache: {
  photos: File[]
  audio: File | null
} = {
  photos: [],
  audio: null,
}

export function clearCreatePostMediaCache(): void {
  createPostMediaCache.photos = []
  createPostMediaCache.audio = null
}
