<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  NButton,
  NCard,
  NDynamicTags,
  NForm,
  NFormItem,
  NImage,
  NImageGroup,
  NInput,
  NModal,
  NPopconfirm,
  NSelect,
  NSpace,
  NSwitch,
  NTabPane,
  NTabs,
  NTag,
  NUpload,
  NUploadDragger,
  useMessage,
  type UploadFileInfo,
} from 'naive-ui'
import type { PostCreatePayload, PostItem, PostSource, PostStatus, PostType } from '../types/post'
import {
  clearCreatePostDraft,
  clearCreatePostMediaCache,
  createPostMediaCache,
  defaultCreatePostDraft,
  loadCreatePostDraft,
  saveCreatePostDraft,
} from '../utils/createPostDraft'
import {
  DEFAULT_PUBLISH_TIME,
  combineLocalDateAndTimeToIso,
  getUpcomingSlots,
  type ScheduleSlot,
} from '../utils/schedule'

const MAX_POST_IMAGES = 10

interface LocalPhotoItem {
  key: string
  file: File
  previewUrl: string
}

const props = defineProps<{
  saving: boolean
  aiLoading: boolean
  channelUsername: string
  posts: PostItem[]
}>()

const emit = defineEmits<{
  (e: 'create', payload: PostCreatePayload, imageFiles: File[], audioFile: File | null): void
  (
    e: 'create-and-publish',
    payload: PostCreatePayload,
    imageFiles: File[],
    audioFile: File | null,
  ): void
  (e: 'generate-song', query: string, instructions?: string): void
  (e: 'generate-image', file: File, instructions?: string): void
}>()

const message = useMessage()

// Hydrate draft from localStorage so switching tabs or reloading keeps everything entered
const initialDraft = loadCreatePostDraft()
const title = ref(initialDraft.title)
const content = ref(initialDraft.content)
const hashtags = ref<string[]>([...initialDraft.hashtags])
const sourceType = ref<PostSource>(initialDraft.sourceType)
const sourceRef = ref(initialDraft.sourceRef)
const status = ref<PostStatus>(initialDraft.status)
const postType = ref<PostType>(initialDraft.postType)
const scheduledDate = ref(initialDraft.scheduledDate)
const scheduledTime = ref(initialDraft.scheduledTime || DEFAULT_PUBLISH_TIME)
const autoPublish = ref(initialDraft.autoPublish)

function fileKey(file: File): string {
  return `${file.name}_${file.size}_${file.lastModified}`
}

// Re-hydrate in-memory selected files when returning from another tab
const postPhotoItems = ref<LocalPhotoItem[]>(
  createPostMediaCache.photos.map((file) => ({
    key: fileKey(file),
    file,
    previewUrl: URL.createObjectURL(file),
  })),
)

const postAudioFile = ref<File | null>(createPostMediaCache.audio)
const postAudioPreviewUrl = ref<string | null>(
  createPostMediaCache.audio ? URL.createObjectURL(createPostMediaCache.audio) : null,
)

// Controlled empty file lists so NUpload accepts repeated drops/selections cleanly
const emptyPhotoUploadList = ref<UploadFileInfo[]>([])
const emptyAudioUploadList = ref<UploadFileInfo[]>([])

// AI Modal state
const showAiModal = ref(false)
const aiMode = ref<'song' | 'image'>('song')
const songQuery = ref('')
const songInstructions = ref('')
const imageInstructions = ref('')
const selectedFile = ref<File | null>(null)
const imagePreviewUrl = ref<string | null>(null)

const sourceOptions = [
  { label: 'Song / Text', value: 'song_text' },
  { label: 'YouTube', value: 'youtube' },
  { label: 'Image', value: 'image' },
]

const statusOptions = [
  { label: 'Draft', value: 'draft' },
  { label: 'Reviewed', value: 'reviewed' },
  { label: 'Approved', value: 'approved' },
]

const postTypeOptions = [
  { label: 'Music Post (Пн / Ср / Пт)', value: 'music' },
  { label: 'Interactive (Сб)', value: 'interactive' },
]

const upcomingSlots = computed(() => getUpcomingSlots(props.posts, 6))

function pickSlot(slot: ScheduleSlot) {
  scheduledDate.value = slot.dateKey
  if (!scheduledTime.value) scheduledTime.value = DEFAULT_PUBLISH_TIME
  postType.value = slot.postType
}

function clearSchedule() {
  scheduledDate.value = ''
  scheduledTime.value = DEFAULT_PUBLISH_TIME
  autoPublish.value = false
}

const normalizedTags = computed(() =>
  hashtags.value
    .map((t) => t.trim())
    .filter(Boolean)
    .map((t) => (t.startsWith('#') ? t : `#${t}`)),
)

const canSubmit = computed(() => Boolean(title.value.trim() && content.value.trim()))

const hasDraftData = computed(
  () =>
    Boolean(title.value.trim()) ||
    Boolean(content.value.trim()) ||
    Boolean(sourceRef.value.trim()) ||
    postPhotoItems.value.length > 0 ||
    Boolean(postAudioFile.value),
)

// Auto-save form fields to localStorage on every change
watch(
  [title, content, hashtags, sourceType, sourceRef, status, postType, scheduledDate, scheduledTime, autoPublish],
  () => {
    saveCreatePostDraft({
      title: title.value,
      content: content.value,
      hashtags: [...hashtags.value],
      sourceType: sourceType.value,
      sourceRef: sourceRef.value,
      status: status.value,
      postType: postType.value,
      scheduledDate: scheduledDate.value,
      scheduledTime: scheduledTime.value,
      autoPublish: autoPublish.value,
    })
  },
  { deep: true },
)

function syncMediaCache() {
  createPostMediaCache.photos = postPhotoItems.value.map((item) => item.file)
  createPostMediaCache.audio = postAudioFile.value
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function handlePostPhotosChange(options: { file: UploadFileInfo; fileList: UploadFileInfo[] }) {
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
    if (postPhotoItems.value.some((item) => item.key === key)) {
      continue
    }
    if (postPhotoItems.value.length >= MAX_POST_IMAGES) {
      exceededLimit = true
      break
    }
    postPhotoItems.value.push({
      key,
      file,
      previewUrl: URL.createObjectURL(file),
    })
  }

  if (exceededLimit) {
    message.warning(`Maximum ${MAX_POST_IMAGES} photos per post (Telegram album limit)`)
  }

  emptyPhotoUploadList.value = []
  syncMediaCache()
}

function removePostPhoto(key: string) {
  const idx = postPhotoItems.value.findIndex((item) => item.key === key)
  if (idx === -1) return
  const [removed] = postPhotoItems.value.splice(idx, 1)
  if (removed) {
    URL.revokeObjectURL(removed.previewUrl)
  }
  syncMediaCache()
}

function clearAllPostPhotos() {
  for (const item of postPhotoItems.value) {
    URL.revokeObjectURL(item.previewUrl)
  }
  postPhotoItems.value = []
  emptyPhotoUploadList.value = []
  syncMediaCache()
}

function clearPostAudioPreview() {
  if (postAudioPreviewUrl.value) {
    URL.revokeObjectURL(postAudioPreviewUrl.value)
    postAudioPreviewUrl.value = null
  }
}

function handlePostAudioChange(options: { file: UploadFileInfo; fileList: UploadFileInfo[] }) {
  const first = options.file?.file || options.fileList[0]?.file || null
  if (!first) return
  clearPostAudioPreview()
  postAudioFile.value = first
  postAudioPreviewUrl.value = URL.createObjectURL(first)
  emptyAudioUploadList.value = []
  syncMediaCache()
}

function clearPostAudio() {
  clearPostAudioPreview()
  postAudioFile.value = null
  emptyAudioUploadList.value = []
  syncMediaCache()
}

function buildPayload(): PostCreatePayload {
  const scheduledIso = scheduledDate.value
    ? combineLocalDateAndTimeToIso(scheduledDate.value, scheduledTime.value || DEFAULT_PUBLISH_TIME)
    : null
  return {
    title: title.value.trim(),
    content: content.value.trim(),
    hashtags: normalizedTags.value,
    source_type: postPhotoItems.value.length > 0 ? 'image' : sourceType.value,
    source_ref: sourceRef.value.trim(),
    status: status.value,
    post_type: postType.value,
    scheduled_at: scheduledIso,
    auto_publish: Boolean(scheduledIso && autoPublish.value),
  }
}

function handleCreateManual() {
  if (!canSubmit.value) return
  emit(
    'create',
    buildPayload(),
    postPhotoItems.value.map((item) => item.file),
    postAudioFile.value,
  )
}

function handleCreateAndPublish() {
  if (!canSubmit.value) return
  emit(
    'create-and-publish',
    buildPayload(),
    postPhotoItems.value.map((item) => item.file),
    postAudioFile.value,
  )
}

function resetManualForm() {
  const fresh = defaultCreatePostDraft()
  title.value = fresh.title
  content.value = fresh.content
  hashtags.value = [...fresh.hashtags]
  sourceType.value = fresh.sourceType
  sourceRef.value = fresh.sourceRef
  status.value = fresh.status
  postType.value = fresh.postType
  scheduledDate.value = fresh.scheduledDate
  scheduledTime.value = fresh.scheduledTime
  autoPublish.value = fresh.autoPublish
  clearAllPostPhotos()
  clearPostAudio()
  clearCreatePostDraft()
  clearCreatePostMediaCache()
}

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

function handleGenerateAi() {
  if (aiMode.value === 'song') {
    if (!songQuery.value.trim()) return
    emit('generate-song', songQuery.value.trim(), songInstructions.value.trim() || undefined)
    showAiModal.value = false
  } else {
    if (!selectedFile.value) return
    emit('generate-image', selectedFile.value, imageInstructions.value.trim() || undefined)
    showAiModal.value = false
  }
}

onBeforeUnmount(() => {
  // Revoke object URLs created for this mount while preserving File objects in createPostMediaCache
  clearPreviewUrl()
  for (const item of postPhotoItems.value) {
    URL.revokeObjectURL(item.previewUrl)
  }
  clearPostAudioPreview()
})

defineExpose({ resetManualForm })
</script>

<template>
  <div class="max-w-3xl mx-auto">
    <NCard>
      <template #header>
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex items-center gap-2">
            <span class="text-lg font-semibold">Create Post</span>
            <NTag v-if="hasDraftData" size="tiny" type="info" :bordered="false">
              Draft auto-saved
            </NTag>
          </div>
          <NButton type="primary" secondary @click="showAiModal = true">
            <template #icon>
              <i class="fa-solid fa-wand-magic-sparkles" />
            </template>
            Create with AI
          </NButton>
        </div>
      </template>

      <NForm label-placement="top">
        <NFormItem label="Title" required>
          <NInput
            v-model:value="title"
            placeholder="Post title"
            maxlength="200"
            show-count
          />
        </NFormItem>

        <NFormItem label="Content" required>
          <NInput
            v-model:value="content"
            type="textarea"
            :autosize="{ minRows: 6, maxRows: 14 }"
            placeholder="Write post text..."
          />
        </NFormItem>

        <NFormItem label="Hashtags">
          <NDynamicTags v-model:value="hashtags" />
        </NFormItem>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <NFormItem label="Source Type">
            <NSelect v-model:value="sourceType" :options="sourceOptions" />
          </NFormItem>

          <NFormItem label="Source Reference">
            <NInput v-model:value="sourceRef" placeholder="YouTube URL or track name" />
          </NFormItem>

          <NFormItem label="Status">
            <NSelect v-model:value="status" :options="statusOptions" />
          </NFormItem>
        </div>

        <!-- Simple Schedule Row -->
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <NFormItem label="Publish Date">
            <NInput
              v-model:value="scheduledDate"
              type="text"
              placeholder="YYYY-MM-DD (optional)"
              clearable
            />
          </NFormItem>
          <NFormItem label="Publish Time">
            <NInput v-model:value="scheduledTime" placeholder="18:00" :disabled="!scheduledDate" />
          </NFormItem>
          <NFormItem label="Post Type">
            <NSelect v-model:value="postType" :options="postTypeOptions" />
          </NFormItem>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div class="flex flex-wrap gap-1.5">
            <NButton
              v-for="slot in upcomingSlots.slice(0, 4)"
              :key="slot.dateKey"
              size="tiny"
              :type="scheduledDate === slot.dateKey ? 'primary' : 'default'"
              :secondary="scheduledDate !== slot.dateKey"
              @click="pickSlot(slot)"
            >
              {{ slot.dayShort }} {{ slot.dateDisplay }}
            </NButton>
            <NButton v-if="scheduledDate" size="tiny" quaternary @click="clearSchedule">
              Clear
            </NButton>
          </div>

          <div v-if="scheduledDate" class="flex items-center gap-2 text-xs">
            <span class="opacity-75">Auto-publish</span>
            <NSwitch v-model:value="autoPublish" size="small" />
          </div>
        </div>

        <div class="grid grid-cols-1 gap-4 md:grid-cols-2 mt-2">
          <!-- Multiple Photo Attachments (published with text / album) -->
          <div class="rounded-lg border border-neutral-700/40 p-3 space-y-2.5">
            <div class="flex items-center justify-between gap-2">
              <span class="text-sm font-medium">
                <i class="fa-solid fa-images mr-1.5" />
                Photos (with Text)
              </span>
              <div class="flex items-center gap-1.5">
                <NTag size="tiny" :type="postPhotoItems.length ? 'success' : 'info'">
                  {{ postPhotoItems.length }} / {{ MAX_POST_IMAGES }}
                </NTag>
                <NButton
                  v-if="postPhotoItems.length > 0"
                  size="tiny"
                  quaternary
                  type="error"
                  @click="clearAllPostPhotos"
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
              :disabled="postPhotoItems.length >= MAX_POST_IMAGES"
              accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
              @change="handlePostPhotosChange"
            >
              <NUploadDragger>
                <div class="py-3 text-center space-y-1">
                  <i class="fa-solid fa-images text-xl" />
                  <div class="text-xs">Drop or click to add 1–10 photos</div>
                  <div class="text-[11px] opacity-65">Published as photo/album with text</div>
                </div>
              </NUploadDragger>
            </NUpload>

            <NImageGroup v-if="postPhotoItems.length > 0">
              <div class="grid grid-cols-2 gap-2">
                <div
                  v-for="(item, idx) in postPhotoItems"
                  :key="item.key"
                  class="relative rounded-md border border-neutral-700/40 p-1.5 space-y-1"
                >
                  <NImage
                    :src="item.previewUrl"
                    :alt="item.file.name"
                    object-fit="cover"
                    width="100%"
                    height="100"
                    class="w-full block rounded cursor-zoom-in"
                  />
                  <div class="flex items-center justify-between gap-1 text-[11px]">
                    <span class="truncate opacity-80" :title="item.file.name">
                      {{ idx + 1 }}. {{ item.file.name }}
                    </span>
                    <NButton
                      size="tiny"
                      quaternary
                      type="error"
                      @click="removePostPhoto(item.key)"
                    >
                      <template #icon>
                        <i class="fa-solid fa-xmark" />
                      </template>
                    </NButton>
                  </div>
                </div>
              </div>
            </NImageGroup>
          </div>

          <!-- Audio Attachment (sent in next message) -->
          <div class="rounded-lg border border-neutral-700/40 p-3 space-y-2.5">
            <div class="flex items-center justify-between gap-2">
              <span class="text-sm font-medium">
                <i class="fa-solid fa-music mr-1.5" />
                Music File (Next Message)
              </span>
              <NTag size="tiny" :type="postAudioFile ? 'success' : 'info'">
                {{ postAudioFile ? 'Attached' : 'MP3 / WAV / FLAC' }}
              </NTag>
            </div>

            <NUpload
              :max="1"
              :default-upload="false"
              :show-file-list="false"
              :file-list="emptyAudioUploadList"
              accept=".mp3,.wav,.flac,.ogg,.m4a,.aac,audio/*"
              @change="handlePostAudioChange"
            >
              <NUploadDragger>
                <div class="py-3 text-center space-y-1">
                  <i class="fa-solid fa-file-audio text-xl" />
                  <div class="text-xs">Drop or click to attach music</div>
                  <div class="text-[11px] opacity-65">Sent as the next message</div>
                </div>
              </NUploadDragger>
            </NUpload>

            <div
              v-if="postAudioFile && postAudioPreviewUrl"
              class="rounded-md border border-neutral-700/40 p-2 space-y-2"
            >
              <div class="flex items-center justify-between gap-2 text-xs">
                <span class="truncate">{{ postAudioFile.name }} ({{ formatFileSize(postAudioFile.size) }})</span>
                <NButton size="tiny" quaternary type="error" @click="clearPostAudio">
                  Remove
                </NButton>
              </div>
              <audio :src="postAudioPreviewUrl" controls class="w-full h-9" />
            </div>
          </div>
        </div>

        <div class="flex flex-wrap justify-end gap-2 pt-4">
          <NButton :disabled="saving" @click="resetManualForm">Clear</NButton>
          <NButton
            type="primary"
            secondary
            :loading="saving"
            :disabled="!canSubmit"
            @click="handleCreateManual"
          >
            <template #icon>
              <i class="fa-solid fa-floppy-disk" />
            </template>
            Save Post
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
                Save &amp; Publish
              </NButton>
            </template>
            Save and publish to {{ channelUsername || 'Telegram channel' }}?
          </NPopconfirm>
        </div>
      </NForm>
    </NCard>

    <NModal
      v-model:show="showAiModal"
      preset="card"
      title="Create with AI"
      style="width: min(560px, 94vw)"
    >
      <NTabs v-model:value="aiMode" type="segment" animated>
        <NTabPane name="song" tab="Song / YouTube">
          <div class="space-y-4 pt-3">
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
                :autosize="{ minRows: 2, maxRows: 5 }"
                placeholder="Tone or focus..."
              />
            </NFormItem>
          </div>
        </NTabPane>

        <NTabPane name="image" tab="Upload Image">
          <div class="space-y-4 pt-3">
            <NUpload
              :max="1"
              :default-upload="false"
              accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
              @change="handleFileChange"
            >
              <NButton secondary>
                <template #icon>
                  <i class="fa-solid fa-image" />
                </template>
                Choose Image (.jpg, .png, .webp)
              </NButton>
            </NUpload>

            <div v-if="imagePreviewUrl" class="rounded-lg border border-neutral-700/40 p-2">
              <img
                :src="imagePreviewUrl"
                alt="Selected cover preview"
                style="max-height: 200px; width: 100%; object-fit: contain; border-radius: 6px;"
              />
            </div>

            <NFormItem label="Instructions (Optional)">
              <NInput
                v-model:value="imageInstructions"
                type="textarea"
                :autosize="{ minRows: 2, maxRows: 5 }"
                placeholder="Describe mood or context..."
              />
            </NFormItem>
          </div>
        </NTabPane>
      </NTabs>

      <template #footer>
        <NSpace justify="end">
          <NButton @click="showAiModal = false">Cancel</NButton>
          <NButton
            type="primary"
            :loading="aiLoading"
            :disabled="aiMode === 'song' ? !songQuery.trim() : !selectedFile"
            @click="handleGenerateAi"
          >
            <template #icon>
              <i class="fa-solid fa-wand-magic-sparkles" />
            </template>
            Generate
          </NButton>
        </NSpace>
      </template>
    </NModal>
  </div>
</template>
