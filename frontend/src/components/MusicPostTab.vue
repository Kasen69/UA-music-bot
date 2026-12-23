<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NDynamicTags,
  NForm,
  NFormItem,
  NImage,
  NImageGroup,
  NInput,
  NPopconfirm,
  NSelect,
  NSpace,
  NTag,
  NUpload,
  NUploadDragger,
  useMessage,
  type UploadFileInfo,
} from 'naive-ui'
import type { PostCreatePayload, PostItem, PostStatus } from '../types/post'

const MAX_POST_IMAGES = 10

interface LocalPhotoItem {
  key: string
  file: File
  previewUrl: string
}

const props = defineProps<{
  saving: boolean
  posts: PostItem[]
  channelUsername: string
}>()

const emit = defineEmits<{
  (
    e: 'create',
    payload: PostCreatePayload,
    imageFiles: File[],
    audioFile: File | null,
    existingPostId: string | null,
  ): void
  (
    e: 'create-and-publish',
    payload: PostCreatePayload,
    imageFiles: File[],
    audioFile: File | null,
    existingPostId: string | null,
  ): void
}>()

const message = useMessage()

const selectedDraftId = ref<string | null>(null)
const title = ref('')
const content = ref('')
const hashtags = ref<string[]>(['#UAMusic'])
const status = ref<PostStatus>('draft')

const photoItems = ref<LocalPhotoItem[]>([])
const emptyPhotoUploadList = ref<UploadFileInfo[]>([])

const selectedAudioFile = ref<File | null>(null)
const audioPreviewUrl = ref<string | null>(null)
const emptyAudioUploadList = ref<UploadFileInfo[]>([])

const draftOptions = computed(() =>
  props.posts
    .filter((p) => p.status === 'draft')
    .map((p) => ({
      label: p.title,
      value: p.id,
    })),
)

const statusOptions = [
  { label: 'Draft', value: 'draft' },
  { label: 'Reviewed', value: 'reviewed' },
  { label: 'Approved', value: 'approved' },
]

const normalizedTags = computed(() =>
  hashtags.value
    .map((t) => t.trim())
    .filter(Boolean)
    .map((t) => (t.startsWith('#') ? t : `#${t}`)),
)

const canSubmit = computed(() => Boolean(title.value.trim() && content.value.trim()))

function fileKey(file: File): string {
  return `${file.name}_${file.size}_${file.lastModified}`
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function handlePhotosChange(options: { file: UploadFileInfo; fileList: UploadFileInfo[] }) {
  const candidates: File[] = []
  if (options.file?.file) {
    candidates.push(options.file.file)
  }
  for (const entry of options.fileList) {
    if (entry.file && !candidates.includes(entry.file)) {
      candidates.push(entry.file)
    }
  }

  let exceededLimit = false
  for (const file of candidates) {
    const key = fileKey(file)
    if (photoItems.value.some((item) => item.key === key)) {
      continue
    }
    if (photoItems.value.length >= MAX_POST_IMAGES) {
      exceededLimit = true
      break
    }
    photoItems.value.push({
      key,
      file,
      previewUrl: URL.createObjectURL(file),
    })
  }

  if (exceededLimit) {
    message.warning(`Maximum ${MAX_POST_IMAGES} photos per post (Telegram album limit)`)
  }
  emptyPhotoUploadList.value = []
}

function removePhoto(key: string) {
  const idx = photoItems.value.findIndex((item) => item.key === key)
  if (idx === -1) return
  const [removed] = photoItems.value.splice(idx, 1)
  if (removed) {
    URL.revokeObjectURL(removed.previewUrl)
  }
}

function clearAllPhotos() {
  for (const item of photoItems.value) {
    URL.revokeObjectURL(item.previewUrl)
  }
  photoItems.value = []
  emptyPhotoUploadList.value = []
}

function clearAudioPreview() {
  if (audioPreviewUrl.value) {
    URL.revokeObjectURL(audioPreviewUrl.value)
    audioPreviewUrl.value = null
  }
}

function handleAudioChange(options: { file: UploadFileInfo; fileList: UploadFileInfo[] }) {
  const first = options.file?.file || options.fileList[0]?.file || null
  if (!first) return
  clearAudioPreview()
  selectedAudioFile.value = first
  audioPreviewUrl.value = URL.createObjectURL(first)
  emptyAudioUploadList.value = []
}

function clearSelectedAudio() {
  clearAudioPreview()
  selectedAudioFile.value = null
  emptyAudioUploadList.value = []
}

function handlePrefillDraft(postId: string | null) {
  selectedDraftId.value = postId
  if (!postId) return
  const draft = props.posts.find((p) => p.id === postId)
  if (!draft) return
  title.value = draft.title
  content.value = draft.content
  hashtags.value = draft.hashtags?.length ? [...draft.hashtags] : ['#UAMusic']
  status.value = draft.status === 'published' ? 'draft' : draft.status
}

function buildPayload(): PostCreatePayload {
  return {
    title: title.value.trim(),
    content: content.value.trim(),
    hashtags: normalizedTags.value,
    source_type: photoItems.value.length > 0 ? 'image' : 'song_text',
    source_ref: '',
    status: status.value,
  }
}

function handleCreate() {
  if (!canSubmit.value) return
  emit(
    'create',
    buildPayload(),
    photoItems.value.map((item) => item.file),
    selectedAudioFile.value,
    selectedDraftId.value,
  )
}

function handleCreateAndPublish() {
  if (!canSubmit.value) return
  emit(
    'create-and-publish',
    buildPayload(),
    photoItems.value.map((item) => item.file),
    selectedAudioFile.value,
    selectedDraftId.value,
  )
}

function resetForm() {
  selectedDraftId.value = null
  title.value = ''
  content.value = ''
  hashtags.value = ['#UAMusic']
  status.value = 'draft'
  clearAllPhotos()
  clearSelectedAudio()
}

onBeforeUnmount(() => {
  clearAllPhotos()
  clearAudioPreview()
})

defineExpose({ resetForm })
</script>

<template>
  <div class="max-w-3xl mx-auto">
    <NCard>
      <template #header>
        <div class="flex items-center justify-between gap-2">
          <span class="text-lg font-semibold">Full Post with Photos &amp; Music File</span>
          <NTag size="small" type="success">
            <template #icon>
              <i class="fa-solid fa-music" />
            </template>
            Multi-Photo + Audio Ready
          </NTag>
        </div>
      </template>

      <NForm label-placement="top">
        <NFormItem label="Prefill from Existing Draft">
          <div class="w-full space-y-1.5">
            <NSelect
              :value="selectedDraftId"
              clearable
              filterable
              :options="draftOptions"
              :placeholder="draftOptions.length ? 'Select a draft to edit & attach media...' : 'No drafts available'"
              :disabled="draftOptions.length === 0"
              @update:value="handlePrefillDraft"
            />
            <div v-if="selectedDraftId" class="text-xs opacity-75">
              <NTag size="tiny" type="info" :bordered="false">
                Editing existing draft — saving updates this post without creating a duplicate
              </NTag>
            </div>
          </div>
        </NFormItem>

        <NFormItem label="Post Title" required>
          <NInput
            v-model:value="title"
            placeholder="Track or post title"
            maxlength="200"
            show-count
          />
        </NFormItem>

        <NFormItem label="Post Content" required>
          <NInput
            v-model:value="content"
            type="textarea"
            :autosize="{ minRows: 6, maxRows: 14 }"
            placeholder="Write the full post text..."
          />
        </NFormItem>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <NFormItem label="Hashtags">
            <NDynamicTags v-model:value="hashtags" />
          </NFormItem>

          <NFormItem label="Status">
            <NSelect v-model:value="status" :options="statusOptions" />
          </NFormItem>
        </div>

        <!-- 1. Multiple Photos Attachment (published with text) -->
        <div class="mt-3 rounded-lg border border-neutral-700/40 p-4 space-y-3">
          <div class="flex items-center justify-between gap-2">
            <span class="text-sm font-medium">
              <i class="fa-solid fa-images mr-2" />
              Attach Photos (Published with Post Text)
            </span>
            <div class="flex items-center gap-2">
              <NTag size="tiny" :type="photoItems.length ? 'success' : 'info'">
                {{ photoItems.length }} / {{ MAX_POST_IMAGES }} (JPG / PNG / WEBP)
              </NTag>
              <NButton
                v-if="photoItems.length > 0"
                size="tiny"
                quaternary
                type="error"
                @click="clearAllPhotos"
              >
                Clear all
              </NButton>
            </div>
          </div>

          <NUpload
            multiple
            :default-upload="false"
            :show-file-list="false"
            :file-list="emptyPhotoUploadList"
            :disabled="photoItems.length >= MAX_POST_IMAGES"
            accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
            @change="handlePhotosChange"
          >
            <NUploadDragger>
              <div class="py-3 text-center space-y-1.5">
                <i class="fa-solid fa-images text-2xl" />
                <div class="text-sm">Click or drag 1–10 photos/covers here</div>
                <div class="text-xs opacity-75">
                  Published together with your post text (as an album if 2+ photos)
                </div>
              </div>
            </NUploadDragger>
          </NUpload>

          <NImageGroup v-if="photoItems.length > 0">
            <div class="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
              <div
                v-for="(item, idx) in photoItems"
                :key="item.key"
                class="rounded-lg border border-neutral-700/40 p-2 space-y-1.5"
              >
                <NImage
                  :src="item.previewUrl"
                  :alt="item.file.name"
                  object-fit="cover"
                  width="100%"
                  height="120"
                  class="w-full block rounded cursor-zoom-in"
                />
                <div class="flex items-center justify-between gap-1 text-xs">
                  <span class="truncate opacity-80" :title="item.file.name">
                    {{ idx + 1 }}. {{ item.file.name }}
                  </span>
                  <NButton size="tiny" quaternary type="error" @click="removePhoto(item.key)">
                    <template #icon>
                      <i class="fa-solid fa-xmark" />
                    </template>
                  </NButton>
                </div>
              </div>
            </div>
          </NImageGroup>
        </div>

        <!-- 2. Music File Attachment (sent in next message) -->
        <div class="mt-4 rounded-lg border border-neutral-700/40 p-4 space-y-3">
          <div class="flex items-center justify-between">
            <span class="text-sm font-medium">
              <i class="fa-solid fa-music mr-2" />
              Attach Music File (Sent in Next Message)
            </span>
            <NTag size="tiny" :type="selectedAudioFile ? 'success' : 'info'">
              {{ selectedAudioFile ? 'Attached' : 'MP3 / WAV / FLAC / OGG / M4A (max 50 MB)' }}
            </NTag>
          </div>

          <NUpload
            :max="1"
            :default-upload="false"
            :show-file-list="false"
            :file-list="emptyAudioUploadList"
            accept=".mp3,.wav,.flac,.ogg,.m4a,.aac,audio/*"
            @change="handleAudioChange"
          >
            <NUploadDragger>
              <div class="py-3 text-center space-y-1.5">
                <i class="fa-solid fa-file-audio text-2xl" />
                <div class="text-sm">Click or drag a music file here</div>
                <div class="text-xs opacity-75">
                  Sent automatically as the next message right after the post
                </div>
              </div>
            </NUploadDragger>
          </NUpload>

          <div
            v-if="selectedAudioFile && audioPreviewUrl"
            class="rounded-lg border border-neutral-700/40 p-3 space-y-2"
          >
            <div class="flex items-center justify-between gap-2 text-xs">
              <div class="flex items-center gap-2 min-w-0">
                <i class="fa-solid fa-headphones shrink-0" />
                <span class="font-medium truncate">{{ selectedAudioFile.name }}</span>
                <span class="opacity-70 shrink-0">({{ formatFileSize(selectedAudioFile.size) }})</span>
              </div>
              <NButton size="tiny" quaternary type="error" @click="clearSelectedAudio">
                Remove
              </NButton>
            </div>
            <audio :src="audioPreviewUrl" controls class="w-full h-9" />
          </div>
        </div>

        <NAlert type="info" :show-icon="false" class="mt-4">
          Message 1: <strong>Photo / Photo Album + Text</strong> (or Text if no photos). Message 2: <strong>Music file</strong> sent immediately right below the post.
        </NAlert>

        <div class="flex flex-wrap justify-end gap-2 pt-4">
          <NSpace>
            <NButton :disabled="saving" @click="resetForm">Clear</NButton>
            <NButton
              type="primary"
              secondary
              :loading="saving"
              :disabled="!canSubmit"
              @click="handleCreate"
            >
              <template #icon>
                <i class="fa-solid fa-floppy-disk" />
              </template>
              {{ selectedDraftId ? 'Update Draft' : 'Save Post' }}
            </NButton>
            <NPopconfirm @positive-click="handleCreateAndPublish">
              <template #trigger>
                <NButton
                  type="success"
                  :loading="saving"
                  :disabled="!canSubmit"
                >
                  <template #icon>
                    <i class="fa-solid fa-paper-plane" />
                  </template>
                  {{ selectedDraftId ? 'Update & Publish' : 'Save & Publish' }}
                </NButton>
              </template>
              {{ selectedDraftId ? 'Update and publish' : 'Save and publish' }} this post to {{ channelUsername || 'Telegram channel' }}?
            </NPopconfirm>
          </NSpace>
        </div>
      </NForm>
    </NCard>
  </div>
</template>
