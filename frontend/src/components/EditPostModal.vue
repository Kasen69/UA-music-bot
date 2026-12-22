<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  NButton,
  NDynamicTags,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NPopconfirm,
  NSelect,
  NSpace,
  NTag,
  NUpload,
  type UploadFileInfo,
  type UploadInst,
} from 'naive-ui'
import { getPostAudioUrl, getPostImageUrl } from '../api/client'
import type { PostItem, PostStatus, PostUpdatePayload } from '../types/post'

const props = defineProps<{
  show: boolean
  post: PostItem | null
  saving?: boolean
  imageBusy?: boolean
  audioBusy?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', value: boolean): void
  (e: 'save', postId: string, payload: PostUpdatePayload): void
  (e: 'publish', postId: string, target: 'channel' | 'manager'): void
  (e: 'upload-image', postId: string, file: File): void
  (e: 'delete-image', postId: string): void
  (e: 'upload-audio', postId: string, file: File): void
  (e: 'delete-audio', postId: string): void
}>()

const title = ref('')
const content = ref('')
const hashtags = ref<string[]>([])
const status = ref<PostStatus>('draft')
const reviewNotes = ref('')
const imageUploadRef = ref<UploadInst | null>(null)
const audioUploadRef = ref<UploadInst | null>(null)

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

const attachedImageFilename = computed(() => {
  if (!props.post?.metadata?.image_stored_name) return null
  const name = props.post.metadata.image_filename
  return typeof name === 'string' && name.trim() ? name : 'photo.jpg'
})

const attachedImageUrl = computed(() => {
  if (!props.post || !attachedImageFilename.value) return null
  return getPostImageUrl(props.post.id, props.post.updated_at)
})

const attachedAudioFilename = computed(() => {
  const name = props.post?.metadata?.audio_filename
  return typeof name === 'string' && name.trim() ? name : null
})

const attachedAudioUrl = computed(() => {
  if (!props.post || !attachedAudioFilename.value) return null
  return getPostAudioUrl(props.post.id, props.post.updated_at)
})

const isMediaBusy = computed(() => Boolean(props.imageBusy || props.audioBusy))

function handleImageSelect(options: { fileList: UploadFileInfo[] }) {
  const file = options.fileList[0]?.file
  if (file && props.post) {
    emit('upload-image', props.post.id, file)
    imageUploadRef.value?.clear()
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
  emit('save', props.post.id, {
    title: title.value.trim(),
    content: content.value.trim(),
    hashtags: normalizedTags.value,
    status: status.value,
    review_notes: reviewNotes.value.trim() || null,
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

        <div class="space-y-3">
          <!-- Attached Photo (published with text) -->
          <div class="rounded-lg border border-neutral-700/40 p-3 space-y-2.5">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span class="text-sm font-medium">
                <i class="fa-solid fa-image mr-2" />
                Attached Photo (Published with Text)
              </span>
              <NSpace size="small">
                <NUpload
                  ref="imageUploadRef"
                  :max="1"
                  :default-upload="false"
                  :show-file-list="false"
                  accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                  @change="handleImageSelect"
                >
                  <NButton size="tiny" secondary :loading="imageBusy">
                    <template #icon>
                      <i class="fa-solid fa-upload" />
                    </template>
                    {{ attachedImageFilename ? 'Replace Photo' : 'Attach Photo' }}
                  </NButton>
                </NUpload>
                <NPopconfirm
                  v-if="attachedImageFilename"
                  @positive-click="emit('delete-image', post.id)"
                >
                  <template #trigger>
                    <NButton size="tiny" type="error" quaternary :loading="imageBusy">
                      <template #icon>
                        <i class="fa-solid fa-trash" />
                      </template>
                      Remove
                    </NButton>
                  </template>
                  Remove attached photo from this post?
                </NPopconfirm>
              </NSpace>
            </div>

            <div v-if="attachedImageFilename && attachedImageUrl" class="space-y-2">
              <div class="text-xs opacity-80 truncate">
                <i class="fa-solid fa-image mr-1.5" />
                {{ attachedImageFilename }}
              </div>
              <img
                :key="attachedImageUrl"
                :src="attachedImageUrl"
                alt="Attached post photo"
                style="max-height: 200px; width: 100%; object-fit: contain; border-radius: 6px;"
              />
            </div>
            <div v-else class="text-xs opacity-60">
              No photo attached. Attach a JPG/PNG/WEBP image to publish it together with the post text.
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
