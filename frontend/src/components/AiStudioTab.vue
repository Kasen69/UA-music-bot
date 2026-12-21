<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NEmpty,
  NForm,
  NFormItem,
  NInput,
  NPopconfirm,
  NSpace,
  NSpin,
  NTabPane,
  NTabs,
  NTag,
  NUpload,
  type UploadFileInfo,
} from 'naive-ui'
import type { PostItem } from '../types/post'

defineProps<{
  loading: boolean
  lastGenerated: PostItem | null
  busyPostId: string | null
  channelUsername: string
}>()

const emit = defineEmits<{
  (e: 'generate-song', query: string, instructions?: string): void
  (e: 'generate-image', file: File, instructions?: string): void
  (e: 'edit', post: PostItem): void
  (e: 'approve', postId: string): void
  (e: 'publish', postId: string, target: 'channel' | 'manager'): void
  (e: 'delete', postId: string): void
}>()

const mode = ref<'song' | 'image'>('song')
const songQuery = ref('')
const songInstructions = ref('')
const imageInstructions = ref('')
const selectedFile = ref<File | null>(null)
const imagePreviewUrl = ref<string | null>(null)

function clearPreviewUrl() {
  if (imagePreviewUrl.value) {
    URL.revokeObjectURL(imagePreviewUrl.value)
    imagePreviewUrl.value = null
  }
}

function handleFileChange(options: { fileList: UploadFileInfo[] }) {
  clearPreviewUrl()
  const first = options.fileList[0]?.file || null
  selectedFile.value = first
  if (first) {
    imagePreviewUrl.value = URL.createObjectURL(first)
  }
}

function submitSong() {
  if (!songQuery.value.trim()) return
  emit('generate-song', songQuery.value.trim(), songInstructions.value.trim() || undefined)
}

function submitImage() {
  if (!selectedFile.value) return
  emit('generate-image', selectedFile.value, imageInstructions.value.trim() || undefined)
}

onBeforeUnmount(() => {
  clearPreviewUrl()
})
</script>

<template>
  <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
    <NCard title="Create with AI">
      <NTabs v-model:value="mode" type="segment" animated>
        <NTabPane name="song" tab="Song / YouTube">
          <NForm label-placement="top" class="pt-3">
            <NFormItem label="YouTube URL or Song Title" required>
              <NInput
                v-model:value="songQuery"
                placeholder="https://www.youtube.com/watch?v=... or Artist - Track"
              />
            </NFormItem>
            <NFormItem label="Instructions (Optional)">
              <NInput
                v-model:value="songInstructions"
                type="textarea"
                :autosize="{ minRows: 3, maxRows: 6 }"
                placeholder="Tone, mood, or formatting notes..."
              />
            </NFormItem>
            <NButton
              type="primary"
              block
              :loading="loading"
              :disabled="!songQuery.trim()"
              @click="submitSong"
            >
              <template #icon>
                <i class="fa-solid fa-wand-magic-sparkles" />
              </template>
              Generate Song Post
            </NButton>
          </NForm>
        </NTabPane>

        <NTabPane name="image" tab="Upload Image">
          <NForm label-placement="top" class="pt-3">
            <NFormItem label="Cover or Photo (.jpg, .png, .webp)" required>
              <NUpload
                :max="1"
                :default-upload="false"
                accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                @change="handleFileChange"
              >
                <NButton secondary>
                  <template #icon>
                    <i class="fa-solid fa-upload" />
                  </template>
                  Upload Image
                </NButton>
              </NUpload>
            </NFormItem>

            <div v-if="imagePreviewUrl" class="mb-4 rounded-lg border border-neutral-700/40 p-2">
              <img
                :src="imagePreviewUrl"
                alt="Uploaded image preview"
                style="max-height: 220px; width: 100%; object-fit: contain; border-radius: 6px;"
              />
            </div>

            <NFormItem label="Instructions (Optional)">
              <NInput
                v-model:value="imageInstructions"
                type="textarea"
                :autosize="{ minRows: 3, maxRows: 6 }"
                placeholder="Describe mood or context..."
              />
            </NFormItem>
            <NButton
              type="primary"
              block
              :loading="loading"
              :disabled="!selectedFile"
              @click="submitImage"
            >
              <template #icon>
                <i class="fa-solid fa-wand-magic-sparkles" />
              </template>
              Analyze Image & Generate
            </NButton>
          </NForm>
        </NTabPane>
      </NTabs>
    </NCard>

    <NCard title="Generated Result">
      <NSpin :show="loading">
        <div v-if="!lastGenerated" class="py-10">
          <NEmpty description="Generate a post to preview, edit, or publish it." />
        </div>

        <div v-else class="space-y-4">
          <NAlert type="success" :show-icon="false">
            Saved as <strong>{{ lastGenerated.status.toUpperCase() }}</strong>
          </NAlert>

          <div class="text-lg font-semibold">{{ lastGenerated.title }}</div>

          <p class="whitespace-pre-line text-sm leading-relaxed">
            {{ lastGenerated.content }}
          </p>

          <div v-if="lastGenerated.hashtags?.length" class="flex flex-wrap gap-1.5">
            <NTag
              v-for="tag in lastGenerated.hashtags"
              :key="tag"
              size="small"
              :bordered="false"
            >
              {{ tag.startsWith('#') ? tag : `#${tag}` }}
            </NTag>
          </div>

          <NSpace class="pt-2" wrap>
            <NButton size="small" secondary @click="emit('edit', lastGenerated)">
              <template #icon>
                <i class="fa-solid fa-pen" />
              </template>
              Edit
            </NButton>
            <NButton
              v-if="lastGenerated.status !== 'approved' && lastGenerated.status !== 'published'"
              size="small"
              secondary
              type="info"
              :loading="busyPostId === lastGenerated.id"
              @click="emit('approve', lastGenerated.id)"
            >
              <template #icon>
                <i class="fa-solid fa-check" />
              </template>
              Approve
            </NButton>
            <NPopconfirm @positive-click="emit('publish', lastGenerated.id, 'channel')">
              <template #trigger>
                <NButton
                  size="small"
                  type="success"
                  secondary
                  :loading="busyPostId === lastGenerated.id"
                >
                  <template #icon>
                    <i class="fa-solid fa-paper-plane" />
                  </template>
                  Publish
                </NButton>
              </template>
              Publish to {{ channelUsername || 'Telegram channel' }}?
            </NPopconfirm>
            <NPopconfirm @positive-click="emit('delete', lastGenerated.id)">
              <template #trigger>
                <NButton
                  size="small"
                  type="error"
                  quaternary
                  :loading="busyPostId === lastGenerated.id"
                >
                  <template #icon>
                    <i class="fa-solid fa-trash" />
                  </template>
                  Delete
                </NButton>
              </template>
              Delete this post?
            </NPopconfirm>
          </NSpace>
        </div>
      </NSpin>
    </NCard>
  </div>
</template>
