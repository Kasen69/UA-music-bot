<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NDynamicTags,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NPopconfirm,
  NSelect,
  NSpace,
  NTabPane,
  NTabs,
  NTag,
  NUpload,
  NUploadDragger,
  type UploadFileInfo,
  type UploadInst,
} from 'naive-ui'
import type { PostCreatePayload, PostSource, PostStatus } from '../types/post'

defineProps<{
  saving: boolean
  aiLoading: boolean
  channelUsername: string
}>()

const emit = defineEmits<{
  (e: 'create', payload: PostCreatePayload, imageFile: File | null, audioFile: File | null): void
  (
    e: 'create-and-publish',
    payload: PostCreatePayload,
    imageFile: File | null,
    audioFile: File | null,
  ): void
  (e: 'generate-song', query: string, instructions?: string): void
  (e: 'generate-image', file: File, instructions?: string): void
}>()

const title = ref('')
const content = ref('')
const hashtags = ref<string[]>(['#UAMusic'])
const sourceType = ref<PostSource>('song_text')
const sourceRef = ref('')
const status = ref<PostStatus>('draft')

// Post photo attachment (published with text)
const photoUploadRef = ref<UploadInst | null>(null)
const postPhotoFile = ref<File | null>(null)
const postPhotoPreviewUrl = ref<string | null>(null)

// Post music attachment (sent in the next message)
const audioUploadRef = ref<UploadInst | null>(null)
const postAudioFile = ref<File | null>(null)
const postAudioPreviewUrl = ref<string | null>(null)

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

const normalizedTags = computed(() =>
  hashtags.value
    .map((t) => t.trim())
    .filter(Boolean)
    .map((t) => (t.startsWith('#') ? t : `#${t}`)),
)

const canSubmit = computed(() => Boolean(title.value.trim() && content.value.trim()))

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function clearPostPhotoPreview() {
  if (postPhotoPreviewUrl.value) {
    URL.revokeObjectURL(postPhotoPreviewUrl.value)
    postPhotoPreviewUrl.value = null
  }
}

function handlePostPhotoChange(options: { fileList: UploadFileInfo[] }) {
  clearPostPhotoPreview()
  const first = options.fileList[0]?.file || null
  postPhotoFile.value = first
  if (first) {
    postPhotoPreviewUrl.value = URL.createObjectURL(first)
  }
}

function clearPostPhoto() {
  clearPostPhotoPreview()
  postPhotoFile.value = null
  photoUploadRef.value?.clear()
}

function clearPostAudioPreview() {
  if (postAudioPreviewUrl.value) {
    URL.revokeObjectURL(postAudioPreviewUrl.value)
    postAudioPreviewUrl.value = null
  }
}

function handlePostAudioChange(options: { fileList: UploadFileInfo[] }) {
  clearPostAudioPreview()
  const first = options.fileList[0]?.file || null
  postAudioFile.value = first
  if (first) {
    postAudioPreviewUrl.value = URL.createObjectURL(first)
  }
}

function clearPostAudio() {
  clearPostAudioPreview()
  postAudioFile.value = null
  audioUploadRef.value?.clear()
}

function buildPayload(): PostCreatePayload {
  return {
    title: title.value.trim(),
    content: content.value.trim(),
    hashtags: normalizedTags.value,
    source_type: postPhotoFile.value ? 'image' : sourceType.value,
    source_ref: sourceRef.value.trim(),
    status: status.value,
  }
}

function handleCreateManual() {
  if (!canSubmit.value) return
  emit('create', buildPayload(), postPhotoFile.value, postAudioFile.value)
}

function handleCreateAndPublish() {
  if (!canSubmit.value) return
  emit('create-and-publish', buildPayload(), postPhotoFile.value, postAudioFile.value)
}

function resetManualForm() {
  title.value = ''
  content.value = ''
  hashtags.value = ['#UAMusic']
  sourceType.value = 'song_text'
  sourceRef.value = ''
  status.value = 'draft'
  clearPostPhoto()
  clearPostAudio()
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
  clearPreviewUrl()
  clearPostPhotoPreview()
  clearPostAudioPreview()
})

defineExpose({ resetManualForm })
</script>

<template>
  <div class="max-w-3xl mx-auto">
    <NCard>
      <template #header>
        <div class="flex flex-wrap items-center justify-between gap-3">
          <span class="text-lg font-semibold">Create Post</span>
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

        <div class="grid grid-cols-1 gap-4 md:grid-cols-2 mt-2">
          <!-- Photo Attachment (published with text) -->
          <div class="rounded-lg border border-neutral-700/40 p-3 space-y-2.5">
            <div class="flex items-center justify-between gap-2">
              <span class="text-sm font-medium">
                <i class="fa-solid fa-image mr-1.5" />
                Photo (with Text)
              </span>
              <NTag size="tiny" :type="postPhotoFile ? 'success' : 'info'">
                {{ postPhotoFile ? 'Attached' : 'JPG / PNG / WEBP' }}
              </NTag>
            </div>

            <NUpload
              ref="photoUploadRef"
              :max="1"
              :default-upload="false"
              accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
              @change="handlePostPhotoChange"
            >
              <NUploadDragger>
                <div class="py-3 text-center space-y-1">
                  <i class="fa-solid fa-image text-xl" />
                  <div class="text-xs">Drop or click to attach photo</div>
                  <div class="text-[11px] opacity-65">Published together with text</div>
                </div>
              </NUploadDragger>
            </NUpload>

            <div
              v-if="postPhotoFile && postPhotoPreviewUrl"
              class="rounded-md border border-neutral-700/40 p-2 space-y-2"
            >
              <div class="flex items-center justify-between gap-2 text-xs">
                <span class="truncate">{{ postPhotoFile.name }} ({{ formatFileSize(postPhotoFile.size) }})</span>
                <NButton size="tiny" quaternary type="error" @click="clearPostPhoto">
                  Remove
                </NButton>
              </div>
              <img
                :src="postPhotoPreviewUrl"
                alt="Attached photo preview"
                style="max-height: 180px; width: 100%; object-fit: contain; border-radius: 6px;"
              />
            </div>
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
              ref="audioUploadRef"
              :max="1"
              :default-upload="false"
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

        <NAlert type="info" :show-icon="false" class="mt-4">
          Telegram flow: <strong>Photo + Text</strong> are published together in the first message, and the <strong>Music file</strong> (if attached) is sent immediately in the next message.
        </NAlert>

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
