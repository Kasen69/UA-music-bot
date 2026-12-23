<script setup lang="ts">
import { computed } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NDescriptions,
  NDescriptionsItem,
  NEmpty,
  NImage,
  NImageGroup,
  NPopconfirm,
  NSpace,
  NTag,
} from 'naive-ui'
import { getPostImageByIdUrl, getPostImagesMeta } from '../api/client'
import type { PostImageMeta, PostItem, TelegramStatus } from '../types/post'

const props = defineProps<{
  telegramStatus: TelegramStatus | null
  loadingStatus: boolean
  syncing: boolean
  posts: PostItem[]
  busyPostId: string | null
}>()

const emit = defineEmits<{
  (e: 'refresh-status'): void
  (e: 'sync-telegram'): void
  (e: 'publish', postId: string, target: 'channel' | 'manager'): void
  (e: 'edit', post: PostItem): void
}>()

const readyToPublish = computed(() =>
  props.posts.filter((p) => p.status !== 'published'),
)

function audioFilename(post: PostItem): string | null {
  const name = post.metadata?.audio_filename
  return typeof name === 'string' && name.trim() ? name : null
}

function postImages(post: PostItem): PostImageMeta[] {
  return getPostImagesMeta(post)
}

function imageCountLabel(post: PostItem): string | null {
  const images = postImages(post)
  if (images.length === 0) return null
  if (images.length === 1) return images[0]?.filename || '1 photo'
  return `${images.length} photos`
}
</script>

<template>
  <div class="space-y-6">
    <NCard title="Telegram Bot">
      <template #header-extra>
        <NSpace size="small">
          <NButton size="small" secondary :loading="syncing" @click="emit('sync-telegram')">
            <template #icon>
              <i class="fa-solid fa-arrows-rotate" />
            </template>
            Sync Deleted Posts
          </NButton>
          <NButton size="small" secondary :loading="loadingStatus" @click="emit('refresh-status')">
            <template #icon>
              <i class="fa-solid fa-rotate" />
            </template>
            Check Connection
          </NButton>
        </NSpace>
      </template>

      <div v-if="telegramStatus?.error" class="mb-4">
        <NAlert type="warning" title="Telegram Bot Notice">
          {{ telegramStatus.error }}
        </NAlert>
      </div>

      <NDescriptions bordered :column="2" label-placement="left" size="small">
        <NDescriptionsItem label="Status">
          <NTag :type="telegramStatus?.connected ? 'success' : 'warning'" size="small">
            {{ telegramStatus?.connected ? 'Connected' : 'Disconnected' }}
          </NTag>
        </NDescriptionsItem>
        <NDescriptionsItem label="Bot Username">
          {{ telegramStatus?.bot_username || 'Not detected' }}
        </NDescriptionsItem>
        <NDescriptionsItem label="Channel">
          {{ telegramStatus?.channel_username || 'Not configured' }}
        </NDescriptionsItem>
        <NDescriptionsItem label="Manager ID">
          {{ telegramStatus?.manager_id ?? 'Not configured' }}
        </NDescriptionsItem>
      </NDescriptions>
    </NCard>

    <NCard title="Ready to Publish">
      <div v-if="readyToPublish.length === 0" class="py-8">
        <NEmpty description="No unpublished posts." />
      </div>

      <div v-else class="space-y-3">
        <div
          v-for="post in readyToPublish"
          :key="post.id"
          class="flex flex-col gap-3 rounded-lg border border-neutral-700/40 p-3 sm:flex-row sm:items-center sm:justify-between"
        >
          <div class="min-w-0 space-y-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-medium truncate">{{ post.title }}</span>
              <NTag size="tiny" class="uppercase">{{ post.status }}</NTag>
              <NTag v-if="imageCountLabel(post)" size="tiny" type="info" :bordered="false">
                <template #icon>
                  <i class="fa-solid fa-images" />
                </template>
                {{ imageCountLabel(post) }}
              </NTag>
              <NTag v-if="audioFilename(post)" size="tiny" type="success" :bordered="false">
                <template #icon>
                  <i class="fa-solid fa-music" />
                </template>
                {{ audioFilename(post) }}
              </NTag>
            </div>
            <div class="text-xs opacity-70 truncate">{{ post.content }}</div>
            <NImageGroup v-if="postImages(post).length > 0">
              <div class="flex flex-wrap gap-1.5 pt-1">
                <NImage
                  v-for="img in postImages(post)"
                  :key="img.id"
                  :src="getPostImageByIdUrl(post.id, img.id, post.updated_at)"
                  :alt="img.filename"
                  object-fit="cover"
                  width="48"
                  height="48"
                  class="rounded border border-neutral-700/40 cursor-zoom-in"
                />
              </div>
            </NImageGroup>
          </div>

          <NSpace size="small" class="shrink-0">
            <NButton size="small" secondary @click="emit('edit', post)">
              <template #icon>
                <i class="fa-solid fa-pen" />
              </template>
              Edit
            </NButton>
            <NButton
              size="small"
              secondary
              type="info"
              :loading="busyPostId === post.id"
              @click="emit('publish', post.id, 'manager')"
            >
              <template #icon>
                <i class="fa-solid fa-user-tie" />
              </template>
              Manager
            </NButton>
            <NPopconfirm @positive-click="emit('publish', post.id, 'channel')">
              <template #trigger>
                <NButton
                  size="small"
                  type="success"
                  :loading="busyPostId === post.id"
                >
                  <template #icon>
                    <i class="fa-solid fa-paper-plane" />
                  </template>
                  Publish
                </NButton>
              </template>
              Publish "{{ post.title }}" to {{ telegramStatus?.channel_username || 'channel' }}?
            </NPopconfirm>
          </NSpace>
        </div>
      </div>
    </NCard>
  </div>
</template>
