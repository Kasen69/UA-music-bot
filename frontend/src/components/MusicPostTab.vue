<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NDynamicTags,
  NForm,
  NFormItem,
  NInput,
  NSelect,
  NTag,
  NUpload,
  NUploadDragger,
} from 'naive-ui'
import type { PostCreatePayload, PostItem, PostStatus } from '../types/post'

const props = defineProps<{
  saving: boolean
  posts: PostItem[]
}>()

const emit = defineEmits<{
  (e: 'create', payload: PostCreatePayload): void
}>()

const selectedDraftId = ref<string | null>(null)
const title = ref('')
const content = ref('')
const hashtags = ref<string[]>(['#UAMusic'])
const status = ref<PostStatus>('draft')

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

function handleCreate() {
  emit('create', {
    title: title.value.trim(),
    content: content.value.trim(),
    hashtags: normalizedTags.value,
    source_type: 'song_text',
    source_ref: selectedDraftId.value ? `draft:${selectedDraftId.value}` : '',
    status: status.value,
  })
}

function resetForm() {
  selectedDraftId.value = null
  title.value = ''
  content.value = ''
  hashtags.value = ['#UAMusic']
  status.value = 'draft'
}

defineExpose({ resetForm })
</script>

<template>
  <div class="max-w-3xl mx-auto">
    <NCard>
      <template #header>
        <div class="flex items-center justify-between gap-2">
          <span class="text-lg font-semibold">Full Post with Music File</span>
          <NTag size="small" type="warning">Audio Upload Disabled</NTag>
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

        <div class="mt-4 rounded-lg border border-neutral-700/40 p-4 opacity-60">
          <div class="mb-2 flex items-center justify-between">
            <span class="text-sm font-medium">
              <i class="fa-solid fa-music mr-2" />
              Attach Music File (Bottom of Post)
            </span>
            <NTag size="tiny" type="default">Disabled</NTag>
          </div>

          <NUpload disabled accept=".mp3,.wav,.flac,.ogg,audio/*">
            <NUploadDragger>
              <div class="py-4 text-center space-y-2">
                <i class="fa-solid fa-file-audio text-2xl" />
                <div class="text-sm">Music file attachment is currently disabled</div>
                <div class="text-xs opacity-75">MP3 / Audio upload will appear at the bottom of the post</div>
              </div>
            </NUploadDragger>
          </NUpload>
        </div>

        <NAlert type="info" :show-icon="false" class="mt-4">
          You can still save the text post now. Attaching an audio file at the bottom of the post is currently disabled.
        </NAlert>

        <div class="flex justify-end gap-2 pt-4">
          <NButton :disabled="saving" @click="resetForm">Clear</NButton>
          <NButton
            type="primary"
            :loading="saving"
            :disabled="!title.trim() || !content.trim()"
            @click="handleCreate"
          >
            <template #icon>
              <i class="fa-solid fa-floppy-disk" />
            </template>
            Save Post
          </NButton>
        </div>
      </NForm>
    </NCard>
  </div>
</template>
