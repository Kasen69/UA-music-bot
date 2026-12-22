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
  NPopconfirm,
  NSelect,
  NSpace,
  NTag,
  NUpload,
  NUploadDragger,
  type UploadFileInfo,
  type UploadInst,
} from 'naive-ui'
import type { PostCreatePayload, PostItem, PostStatus } from '../types/post'

const props = defineProps<{
  saving: boolean
  posts: PostItem[]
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
}>()

const selectedDraftId = ref<string | null>(null)
const title = ref('')
const content = ref('')
const hashtags = ref<string[]>(['#UAMusic'])
const status = ref<PostStatus>('draft')

const photoUploadRef = ref<UploadInst | null>(null)
const selectedPhotoFile = ref<File | null>(null)
const photoPreviewUrl = ref<string | null>(null)

const uploadRef = ref<UploadInst | null>(null)
const selectedAudioFile = ref<File | null>(null)
const audioPreviewUrl = ref<string | null>(null)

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

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function clearPhotoPreview() {
  if (photoPreviewUrl.value) {
    URL.revokeObjectURL(photoPreviewUrl.value)
    photoPreviewUrl.value = null
  }
}

function handlePhotoChange(options: { fileList: UploadFileInfo[] }) {
  clearPhotoPreview()
  const first = options.fileList[0]?.file || null
  selectedPhotoFile.value = first
  if (first) {
    photoPreviewUrl.value = URL.createObjectURL(first)
  }
}

function clearSelectedPhoto() {
  clearPhotoPreview()
  selectedPhotoFile.value = null
  photoUploadRef.value?.clear()
}

function clearAudioPreview() {
  if (audioPreviewUrl.value) {
    URL.revokeObjectURL(audioPreviewUrl.value)
    audioPreviewUrl.value = null
  }
}

function handleAudioChange(options: { fileList: UploadFileInfo[] }) {
  clearAudioPreview()
  const first = options.fileList[0]?.file || null
  selectedAudioFile.value = first
  if (first) {
    audioPreviewUrl.value = URL.createObjectURL(first)
  }
}

function clearSelectedAudio() {
  clearAudioPreview()
  selectedAudioFile.value = null
  uploadRef.value?.clear()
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
    source_type: selectedPhotoFile.value ? 'image' : 'song_text',
    source_ref: selectedDraftId.value ? `draft:${selectedDraftId.value}` : '',
    status: status.value,
  }
}

function handleCreate() {
  if (!canSubmit.value) return
  emit('create', buildPayload(), selectedPhotoFile.value, selectedAudioFile.value)
}

function handleCreateAndPublish() {
  if (!canSubmit.value) return
  emit('create-and-publish', buildPayload(), selectedPhotoFile.value, selectedAudioFile.value)
}

function resetForm() {
  selectedDraftId.value = null
  title.value = ''
  content.value = ''
  hashtags.value = ['#UAMusic']
  status.value = 'draft'
  clearSelectedPhoto()
  clearSelectedAudio()
}

onBeforeUnmount(() => {
  clearPhotoPreview()
  clearAudioPreview()
})

defineExpose({ resetForm })
</script>

<template>
  <div class="max-w-3xl mx-auto">
    <NCard>
      <template #header>
        <div class="flex items-center justify-between gap-2">
          <span class="text-lg font-semibold">Full Post with Photo &amp; Music File</span>
          <NTag size="small" type="success">
            <template #icon>
              <i class="fa-solid fa-music" />
            </template>
            Photo + Audio Ready
          </NTag>
        </div>
      </template>

      <NForm label-placement="top">
        <NFormItem label="Prefill from Existing Draft">
          <NSelect
            :value="selectedDraftId"
            clearable
            filterable
            :options="draftOptions"
            :placeholder="draftOptions.length ? 'Select a draft to prefill...' : 'No drafts available'"
            :disabled="draftOptions.length === 0"
            @update:value="handlePrefillDraft"
          />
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

        <!-- 1. Photo Attachment (published with text) -->
        <div class="mt-3 rounded-lg border border-neutral-700/40 p-4 space-y-3">
          <div class="flex items-center justify-between">
            <span class="text-sm font-medium">
              <i class="fa-solid fa-image mr-2" />
              Attach Photo (Published with Post Text)
            </span>
            <NTag size="tiny" :type="selectedPhotoFile ? 'success' : 'info'">
              {{ selectedPhotoFile ? 'Attached' : 'JPG / PNG / WEBP (max 10 MB)' }}
            </NTag>
          </div>

          <NUpload
            ref="photoUploadRef"
            :max="1"
            :default-upload="false"
            accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
            @change="handlePhotoChange"
          >
            <NUploadDragger>
              <div class="py-3 text-center space-y-1.5">
                <i class="fa-solid fa-image text-2xl" />
                <div class="text-sm">Click or drag a photo/cover here</div>
                <div class="text-xs opacity-75">
                  Published together with your post text in Message 1
                </div>
              </div>
            </NUploadDragger>
          </NUpload>

          <div
            v-if="selectedPhotoFile && photoPreviewUrl"
            class="rounded-lg border border-neutral-700/40 p-3 space-y-2"
          >
            <div class="flex items-center justify-between gap-2 text-xs">
              <div class="flex items-center gap-2 min-w-0">
                <i class="fa-solid fa-image shrink-0" />
                <span class="font-medium truncate">{{ selectedPhotoFile.name }}</span>
                <span class="opacity-70 shrink-0">({{ formatFileSize(selectedPhotoFile.size) }})</span>
              </div>
              <NButton size="tiny" quaternary type="error" @click="clearSelectedPhoto">
                Remove
              </NButton>
            </div>
            <img
              :src="photoPreviewUrl"
              alt="Selected photo preview"
              style="max-height: 220px; width: 100%; object-fit: contain; border-radius: 6px;"
            />
          </div>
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
            ref="uploadRef"
            :max="1"
            :default-upload="false"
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
          Message 1: <strong>Photo + Text</strong> (or Text if no photo). Message 2: <strong>Music file</strong> sent immediately right below the post.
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
              Save and publish this post to {{ channelUsername || 'Telegram channel' }}?
            </NPopconfirm>
          </NSpace>
        </div>
      </NForm>
    </NCard>
  </div>
</template>
