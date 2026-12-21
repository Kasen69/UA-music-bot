<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import {
  NButton,
  NCard,
  NDynamicTags,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NSelect,
  NSpace,
  NTabPane,
  NTabs,
  NUpload,
  type UploadFileInfo,
} from 'naive-ui'
import type { PostCreatePayload, PostSource, PostStatus } from '../types/post'

defineProps<{
  saving: boolean
  aiLoading: boolean
}>()

const emit = defineEmits<{
  (e: 'create', payload: PostCreatePayload): void
  (e: 'generate-song', query: string, instructions?: string): void
  (e: 'generate-image', file: File, instructions?: string): void
}>()

const title = ref('')
const content = ref('')
const hashtags = ref<string[]>(['#UAMusic'])
const sourceType = ref<PostSource>('song_text')
const sourceRef = ref('')
const status = ref<PostStatus>('draft')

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

function handleCreateManual() {
  emit('create', {
    title: title.value.trim(),
    content: content.value.trim(),
    hashtags: normalizedTags.value,
    source_type: sourceType.value,
    source_ref: sourceRef.value.trim(),
    status: status.value,
  })
}

function resetManualForm() {
  title.value = ''
  content.value = ''
  hashtags.value = ['#UAMusic']
  sourceType.value = 'song_text'
  sourceRef.value = ''
  status.value = 'draft'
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

        <div class="flex justify-end gap-2 pt-2">
          <NButton :disabled="saving" @click="resetManualForm">Clear</NButton>
          <NButton
            type="primary"
            :loading="saving"
            :disabled="!title.trim() || !content.trim()"
            @click="handleCreateManual"
          >
            <template #icon>
              <i class="fa-solid fa-floppy-disk" />
            </template>
            Save Post
          </NButton>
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
