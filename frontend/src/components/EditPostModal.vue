<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  NButton,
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
  NTag,
  NUpload,
  type UploadFileInfo,
  type UploadInst,
} from 'naive-ui'
import { getPostAudioUrl, getPostImageByIdUrl, getPostImagesMeta } from '../api/client'
import type { PostItem, PostStatus, PostType, PostUpdatePayload } from '../types/post'
import {
  DEFAULT_PUBLISH_TIME,
  combineLocalDateAndTimeToIso,
  getUpcomingSlots,
  isoToLocalDateKey,
  isoToLocalTime,
  type ScheduleSlot,
} from '../utils/schedule'

const MAX_POST_IMAGES = 10

const props = defineProps<{
  show: boolean
  post: PostItem | null
  posts?: PostItem[]
  saving?: boolean
  imageBusy?: boolean
  audioBusy?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', value: boolean): void
  (e: 'save', postId: string, payload: PostUpdatePayload): void
  (e: 'publish', postId: string, target: 'channel' | 'manager'): void
  (e: 'upload-images', postId: string, files: File[]): void
  (e: 'delete-image-by-id', postId: string, imageId: string): void
  (e: 'delete-all-images', postId: string): void
  (e: 'upload-audio', postId: string, file: File): void
  (e: 'delete-audio', postId: string): void
}>()

const title = ref('')
const content = ref('')
const hashtags = ref<string[]>([])
const status = ref<PostStatus>('draft')
const reviewNotes = ref('')
const postType = ref<PostType>('music')
const scheduledDate = ref('')
const scheduledTime = ref(DEFAULT_PUBLISH_TIME)
const autoPublish = ref(false)
const emptyImageUploadList = ref<UploadFileInfo[]>([])
const audioUploadRef = ref<UploadInst | null>(null)

const postTypeOptions = [
  { label: 'Music Post (Пн / Ср / Пт)', value: 'music' },
  { label: 'Interactive (Сб)', value: 'interactive' },
]

const upcomingSlots = computed(() => getUpcomingSlots(props.posts || [], 6))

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

let pendingImageFiles: File[] = []
let imageFlushScheduled = false

const statusOptions = [
  { label: 'Draft', value: 'draft' },
  { label: 'Reviewed', value: 'reviewed' },
  { label: 'Approved', value: 'approved' },
  { label: 'Published', value: 'published' },
]

watch(
  () => props.post,
  (post) => {
    if (post) {
      title.value = post.title
      content.value = post.content
      hashtags.value = [...(post.hashtags || [])]
      status.value = post.status
      reviewNotes.value = post.review_notes || ''
      postType.value = post.post_type || 'music'
      scheduledDate.value = isoToLocalDateKey(post.scheduled_at) || ''
      scheduledTime.value = isoToLocalTime(post.scheduled_at)
      autoPublish.value = Boolean(post.auto_publish)
    }
  },
  { immediate: true },
)

const normalizedTags = computed(() =>
  hashtags.value
    .map((t) => t.trim())
    .filter(Boolean)
    .map((t) => (t.startsWith('#') ? t : `#${t}`)),
)

const attachedImages = computed(() => getPostImagesMeta(props.post))

const attachedAudioFilename = computed(() => {
  const name = props.post?.metadata?.audio_filename
  return typeof name === 'string' && name.trim() ? name : null
})

const attachedAudioUrl = computed(() => {
  if (!props.post || !attachedAudioFilename.value) return null
  return getPostAudioUrl(props.post.id, props.post.updated_at)
})

const isMediaBusy = computed(() => Boolean(props.imageBusy || props.audioBusy))

function handleImagesSelect(options: { file: UploadFileInfo; fileList: UploadFileInfo[] }) {
  if (!props.post) return
  const candidates: File[] = []
  if (options.file?.file) candidates.push(options.file.file)
  for (const entry of options.fileList) {
    if (entry.file && !candidates.includes(entry.file)) {
      candidates.push(entry.file)
    }
  }
  for (const file of candidates) {
    if (!pendingImageFiles.includes(file)) {
      pendingImageFiles.push(file)
    }
  }
  emptyImageUploadList.value = []

  if (!imageFlushScheduled && pendingImageFiles.length > 0) {
    imageFlushScheduled = true
    queueMicrotask(() => {
      const batch = pendingImageFiles
      pendingImageFiles = []
      imageFlushScheduled = false
      if (props.post && batch.length > 0) {
        emit('upload-images', props.post.id, batch)
      }
    })
  }
}

function handleAudioSelect(options: { fileList: UploadFileInfo[] }) {
  const file = options.fileList[0]?.file
  if (file && props.post) {
    emit('upload-audio', props.post.id, file)
    audioUploadRef.value?.clear()
  }
}

function handleSave() {
  if (!props.post) return
  const scheduledIso = scheduledDate.value.trim()
    ? combineLocalDateAndTimeToIso(
        scheduledDate.value.trim(),
        scheduledTime.value.trim() || DEFAULT_PUBLISH_TIME,
      )
    : null
  emit('save', props.post.id, {
    title: title.value.trim(),
    content: content.value.trim(),
    hashtags: normalizedTags.value,
    status: status.value,
    review_notes: reviewNotes.value.trim() || null,
    post_type: postType.value,
    scheduled_at: scheduledIso,
    clear_schedule: !scheduledIso,
    auto_publish: Boolean(scheduledIso && autoPublish.value),
  })
}
</script>

<template>
  <NModal
    :show="show"
    preset="card"
    title="Edit Post"
    style="width: min(740px, 94vw)"
    :mask-closable="!saving && !isMediaBusy"
    @update:show="(val) => emit('update:show', val)"
  >
    <template v-if="post">
      <div class="mb-3 flex flex-wrap items-center gap-2 text-xs opacity-75">
        <NTag size="small" type="info">{{ post.source_type }}</NTag>
        <span class="font-mono">{{ post.id }}</span>
      </div>

      <NForm label-placement="top">
        <NFormItem label="Title">
          <NInput v-model:value="title" placeholder="Post title" maxlength="200" show-count />
        </NFormItem>

        <NFormItem label="Content">
          <NInput
            v-model:value="content"
            type="textarea"
            :autosize="{ minRows: 6, maxRows: 14 }"
            placeholder="Write or refine your post..."
          />
        </NFormItem>

        <NFormItem label="Hashtags">
          <NDynamicTags v-model:value="hashtags" />
        </NFormItem>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <NFormItem label="Status">
            <NSelect v-model:value="status" :options="statusOptions" />
          </NFormItem>

          <NFormItem label="Review Notes">
            <NInput v-model:value="reviewNotes" placeholder="Optional notes" />
          </NFormItem>
        </div>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <NFormItem label="Publish Date">
            <NInput v-model:value="scheduledDate" placeholder="YYYY-MM-DD" clearable />
          </NFormItem>
          <NFormItem label="Time">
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

        <div class="space-y-3">
          <!-- Attached Photos (published together with text / album) -->
          <div class="rounded-lg border border-neutral-700/40 p-3 space-y-2.5">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center gap-2">
                <span class="text-sm font-medium">
                  <i class="fa-solid fa-images mr-2" />
                  Attached Photos (Published with Text)
                </span>
                <NTag size="tiny" :type="attachedImages.length ? 'success' : 'default'">
                  {{ attachedImages.length }} / {{ MAX_POST_IMAGES }}
                </NTag>
              </div>
              <NSpace size="small">
                <NUpload
                  multiple
                  :default-upload="false"
                  :show-file-list="false"
                  :file-list="emptyImageUploadList"
                  :disabled="imageBusy || attachedImages.length >= MAX_POST_IMAGES"
                  accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                  @change="handleImagesSelect"
                >
                  <NButton
                    size="tiny"
                    secondary
                    :loading="imageBusy"
                    :disabled="attachedImages.length >= MAX_POST_IMAGES"
                  >
                    <template #icon>
                      <i class="fa-solid fa-upload" />
                    </template>
                    Add Photos
                  </NButton>
                </NUpload>
                <NPopconfirm
                  v-if="attachedImages.length > 0"
                  @positive-click="emit('delete-all-images', post.id)"
                >
                  <template #trigger>
                    <NButton size="tiny" type="error" quaternary :loading="imageBusy">
                      <template #icon>
                        <i class="fa-solid fa-trash" />
                      </template>
                      Remove All
                    </NButton>
                  </template>
                  Remove all {{ attachedImages.length }} attached photo(s)?
                </NPopconfirm>
              </NSpace>
            </div>

            <NImageGroup v-if="attachedImages.length > 0">
              <div class="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
                <div
                  v-for="(img, idx) in attachedImages"
                  :key="img.id"
                  class="rounded-md border border-neutral-700/40 p-1.5 space-y-1"
                >
                  <NImage
                    :src="getPostImageByIdUrl(post.id, img.id, post.updated_at)"
                    :alt="img.filename"
                    object-fit="cover"
                    width="100%"
                    height="110"
                    class="w-full block rounded cursor-zoom-in"
                  />
                  <div class="flex items-center justify-between gap-1 text-xs">
                    <span class="truncate opacity-80" :title="img.filename">
                      {{ idx + 1 }}. {{ img.filename }}
                    </span>
                    <NButton
                      size="tiny"
                      quaternary
                      type="error"
                      :disabled="imageBusy"
                      @click="emit('delete-image-by-id', post.id, img.id)"
                    >
                      <template #icon>
                        <i class="fa-solid fa-xmark" />
                      </template>
                    </NButton>
                  </div>
                </div>
              </div>
            </NImageGroup>
            <div v-else class="text-xs opacity-60">
              No photos attached. Add 1–10 JPG/PNG/WEBP images to publish with the post text (2+ photos are published as a Telegram album).
            </div>
          </div>

          <!-- Attached Music File (sent in next message) -->
          <div class="rounded-lg border border-neutral-700/40 p-3 space-y-2.5">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span class="text-sm font-medium">
                <i class="fa-solid fa-music mr-2" />
                Attached Music File (Sent in Next Message)
              </span>
              <NSpace size="small">
                <NUpload
                  ref="audioUploadRef"
                  :max="1"
                  :default-upload="false"
                  :show-file-list="false"
                  accept=".mp3,.wav,.flac,.ogg,.m4a,.aac,audio/*"
                  @change="handleAudioSelect"
                >
                  <NButton size="tiny" secondary :loading="audioBusy">
                    <template #icon>
                      <i class="fa-solid fa-upload" />
                    </template>
                    {{ attachedAudioFilename ? 'Replace Audio' : 'Attach Audio' }}
                  </NButton>
                </NUpload>
                <NPopconfirm
                  v-if="attachedAudioFilename"
                  @positive-click="emit('delete-audio', post.id)"
                >
                  <template #trigger>
                    <NButton size="tiny" type="error" quaternary :loading="audioBusy">
                      <template #icon>
                        <i class="fa-solid fa-trash" />
                      </template>
                      Remove
                    </NButton>
                  </template>
                  Remove attached audio from this post?
                </NPopconfirm>
              </NSpace>
            </div>

            <div v-if="attachedAudioFilename && attachedAudioUrl" class="space-y-2">
              <div class="text-xs opacity-80 truncate">
                <i class="fa-solid fa-headphones mr-1.5" />
                {{ attachedAudioFilename }}
              </div>
              <audio :key="attachedAudioUrl" :src="attachedAudioUrl" controls class="w-full h-9" />
            </div>
            <div v-else class="text-xs opacity-60">
              No audio file attached. Attach an MP3/WAV/FLAC/OGG/M4A file to send it right after the post.
            </div>
          </div>
        </div>
      </NForm>
    </template>

    <template #footer>
      <div class="flex flex-wrap items-center justify-between gap-2">
        <NSpace>
          <NButton
            v-if="post"
            secondary
            type="info"
            :disabled="saving || isMediaBusy"
            @click="emit('publish', post.id, 'manager')"
          >
            <template #icon>
              <i class="fa-solid fa-user-tie" />
            </template>
            Manager
          </NButton>
          <NButton
            v-if="post"
            secondary
            type="success"
            :disabled="saving || isMediaBusy"
            @click="emit('publish', post.id, 'channel')"
          >
            <template #icon>
              <i class="fa-solid fa-paper-plane" />
            </template>
            Publish
          </NButton>
        </NSpace>

        <NSpace>
          <NButton :disabled="saving || isMediaBusy" @click="emit('update:show', false)">Cancel</NButton>
          <NButton
            type="primary"
            :loading="saving"
            :disabled="isMediaBusy || !title.trim() || !content.trim()"
            @click="handleSave"
          >
            <template #icon>
              <i class="fa-solid fa-floppy-disk" />
            </template>
            Save
          </NButton>
        </NSpace>
      </div>
    </template>
  </NModal>
</template>
