<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  NButton,
  NCard,
  NEmpty,
  NImage,
  NImageGroup,
  NInput,
  NPopconfirm,
  NRadioButton,
  NRadioGroup,
  NSpace,
  NSpin,
  NTag,
} from 'naive-ui'
import { getPostImageByIdUrl, getPostImagesMeta } from '../api/client'
import type { PostImageMeta, PostItem, PostStatus } from '../types/post'
import { formatScheduledBadge } from '../utils/schedule'

const props = defineProps<{
  posts: PostItem[]
  loading: boolean
  syncing: boolean
  busyPostId: string | null
  channelUsername: string
}>()

const emit = defineEmits<{
  (e: 'refresh'): void
  (e: 'sync-telegram'): void
  (e: 'edit', post: PostItem): void
  (e: 'approve', postId: string): void
  (e: 'publish', postId: string, target: 'channel' | 'manager'): void
  (e: 'delete', postId: string): void
  (e: 'go-create'): void
}>()

const statusFilter = ref<'all' | PostStatus>('all')
const searchQuery = ref('')

const statusCounts = computed(() => {
  const counts: Record<'all' | PostStatus, number> = {
    all: props.posts.length,
    draft: 0,
    reviewed: 0,
    approved: 0,
    published: 0,
  }
  for (const post of props.posts) {
    counts[post.status] = (counts[post.status] || 0) + 1
  }
  return counts
})

const filteredPosts = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return props.posts.filter((post) => {
    if (statusFilter.value !== 'all' && post.status !== statusFilter.value) {
      return false
    }
    if (!q) return true
    const haystack = [
      post.title,
      post.content,
      post.source_ref,
      ...(post.hashtags || []),
    ]
      .join(' ')
      .toLowerCase()
    return haystack.includes(q)
  })
})

function statusTagType(status: PostStatus): 'default' | 'info' | 'success' | 'warning' {
  switch (status) {
    case 'published':
      return 'success'
    case 'approved':
      return 'info'
    case 'reviewed':
      return 'warning'
    default:
      return 'default'
  }
}

function sourceLabel(source: string): string {
  switch (source) {
    case 'youtube':
      return 'YouTube'
    case 'image':
      return 'Image'
    default:
      return 'Text'
  }
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString()
  } catch {
    return iso
  }
}

function audioFilename(post: PostItem): string | null {
  const name = post.metadata?.audio_filename
  return typeof name === 'string' && name.trim() ? name : null
}

function postImages(post: PostItem): PostImageMeta[] {
  return getPostImagesMeta(post)
}
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
      <NRadioGroup v-model:value="statusFilter" size="small">
        <NRadioButton value="all">All ({{ statusCounts.all }})</NRadioButton>
        <NRadioButton value="draft">Draft ({{ statusCounts.draft }})</NRadioButton>
        <NRadioButton value="reviewed">Reviewed ({{ statusCounts.reviewed }})</NRadioButton>
        <NRadioButton value="approved">Approved ({{ statusCounts.approved }})</NRadioButton>
        <NRadioButton value="published">Published ({{ statusCounts.published }})</NRadioButton>
      </NRadioGroup>

      <div class="flex items-center gap-2">
        <NInput
          v-model:value="searchQuery"
          clearable
          size="small"
          placeholder="Search posts..."
          class="w-full md:w-72"
        />
        <NButton size="small" secondary :loading="syncing" @click="emit('sync-telegram')">
          <template #icon>
            <i class="fa-brands fa-telegram" />
          </template>
          Sync TG
        </NButton>
        <NButton size="small" secondary :loading="loading" @click="emit('refresh')">
          <template #icon>
            <i class="fa-solid fa-rotate" />
          </template>
          Refresh
        </NButton>
      </div>
    </div>

    <NSpin :show="loading">
      <div v-if="!loading && filteredPosts.length === 0" class="py-12">
        <NEmpty description="No posts found.">
          <template #extra>
            <NButton type="primary" size="small" @click="emit('go-create')">
              <template #icon>
                <i class="fa-solid fa-plus" />
              </template>
              Create Post
            </NButton>
          </template>
        </NEmpty>
      </div>

      <div v-else class="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <NCard
          v-for="post in filteredPosts"
          :key="post.id"
          size="small"
          class="flex flex-col justify-between"
        >
          <template #header>
            <div class="flex items-start justify-between gap-2">
              <div class="font-semibold text-base leading-snug line-clamp-2">
                {{ post.title }}
              </div>
              <NTag :type="statusTagType(post.status)" size="small" class="shrink-0 uppercase">
                {{ post.status }}
              </NTag>
            </div>
          </template>

          <div class="space-y-3">
            <div class="flex flex-wrap items-center gap-2 text-xs opacity-70">
              <NTag size="tiny" bordered>{{ sourceLabel(post.source_type) }}</NTag>
              <NTag
                v-if="post.post_type === 'interactive'"
                size="tiny"
                type="warning"
                :bordered="false"
              >
                Interactive
              </NTag>
              <NTag
                v-if="post.scheduled_at"
                size="tiny"
                :type="post.auto_publish ? 'primary' : 'default'"
                :bordered="true"
              >
                <template #icon>
                  <i class="fa-regular fa-calendar" />
                </template>
                {{ formatScheduledBadge(post.scheduled_at) }}{{ post.auto_publish ? ' (Auto)' : '' }}
              </NTag>
              <NTag v-if="postImages(post).length > 0" size="tiny" type="info" :bordered="false">
                <template #icon>
                  <i class="fa-solid fa-images" />
                </template>
                {{
                  postImages(post).length === 1
                    ? postImages(post)[0]?.filename
                    : `${postImages(post).length} photos`
                }}
              </NTag>
              <NTag v-if="audioFilename(post)" size="tiny" type="success" :bordered="false">
                <template #icon>
                  <i class="fa-solid fa-music" />
                </template>
                {{ audioFilename(post) }}
              </NTag>
              <span>{{ formatDate(post.updated_at || post.created_at) }}</span>
            </div>

            <NImageGroup v-if="postImages(post).length === 1">
              <div class="rounded-md overflow-hidden border border-neutral-700/30">
                <NImage
                  :src="getPostImageByIdUrl(post.id, postImages(post)[0]?.id || 'legacy', post.updated_at)"
                  :alt="post.title"
                  object-fit="cover"
                  width="100%"
                  height="180"
                  class="w-full block cursor-zoom-in"
                />
              </div>
            </NImageGroup>

            <NImageGroup v-else-if="postImages(post).length > 1">
              <div class="grid grid-cols-3 gap-1.5">
                <div
                  v-for="img in postImages(post)"
                  :key="img.id"
                  class="rounded-md overflow-hidden border border-neutral-700/30"
                >
                  <NImage
                    :src="getPostImageByIdUrl(post.id, img.id, post.updated_at)"
                    :alt="img.filename"
                    object-fit="cover"
                    width="100%"
                    height="84"
                    class="w-full block cursor-zoom-in"
                  />
                </div>
              </div>
            </NImageGroup>

            <p class="whitespace-pre-line text-sm leading-relaxed line-clamp-6">
              {{ post.content }}
            </p>

            <div v-if="post.hashtags?.length" class="flex flex-wrap gap-1.5">
              <NTag
                v-for="tag in post.hashtags"
                :key="tag"
                size="small"
                :bordered="false"
              >
                {{ tag.startsWith('#') ? tag : `#${tag}` }}
              </NTag>
            </div>
          </div>

          <template #action>
            <div class="flex flex-wrap items-center justify-between gap-2">
              <NSpace size="small">
                <NButton
                  size="small"
                  secondary
                  :disabled="busyPostId === post.id"
                  @click="emit('edit', post)"
                >
                  <template #icon>
                    <i class="fa-solid fa-pen" />
                  </template>
                  Edit
                </NButton>

                <NButton
                  v-if="post.status !== 'approved' && post.status !== 'published'"
                  size="small"
                  secondary
                  type="info"
                  :loading="busyPostId === post.id"
                  @click="emit('approve', post.id)"
                >
                  <template #icon>
                    <i class="fa-solid fa-check" />
                  </template>
                  Approve
                </NButton>

                <NPopconfirm @positive-click="emit('publish', post.id, 'channel')">
                  <template #trigger>
                    <NButton
                      size="small"
                      type="success"
                      secondary
                      :loading="busyPostId === post.id"
                    >
                      <template #icon>
                        <i class="fa-solid fa-paper-plane" />
                      </template>
                      Publish
                    </NButton>
                  </template>
                  Publish to {{ channelUsername || 'Telegram channel' }}?
                </NPopconfirm>

                <NButton
                  size="small"
                  quaternary
                  :loading="busyPostId === post.id"
                  @click="emit('publish', post.id, 'manager')"
                >
                  <template #icon>
                    <i class="fa-solid fa-user-tie" />
                  </template>
                  Manager
                </NButton>
              </NSpace>

              <NPopconfirm @positive-click="emit('delete', post.id)">
                <template #trigger>
                  <NButton
                    size="small"
                    type="error"
                    quaternary
                    :loading="busyPostId === post.id"
                  >
                    <template #icon>
                      <i class="fa-solid fa-trash" />
                    </template>
                  </NButton>
                </template>
                Delete this post?
              </NPopconfirm>
            </div>
          </template>
        </NCard>
      </div>
    </NSpin>
  </div>
</template>
