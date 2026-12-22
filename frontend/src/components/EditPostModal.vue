<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  NButton,
  NDynamicTags,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NSelect,
  NSpace,
  NTag,
} from 'naive-ui'
import type { PostItem, PostStatus, PostUpdatePayload } from '../types/post'

const props = defineProps<{
  show: boolean
  post: PostItem | null
  saving?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', value: boolean): void
  (e: 'save', postId: string, payload: PostUpdatePayload): void
  (e: 'publish', postId: string, target: 'channel' | 'manager'): void
}>()

const title = ref('')
const content = ref('')
const hashtags = ref<string[]>([])
const status = ref<PostStatus>('draft')
const reviewNotes = ref('')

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
    style="width: min(720px, 94vw)"
    :mask-closable="!saving"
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
      </NForm>
    </template>

    <template #footer>
      <div class="flex flex-wrap items-center justify-between gap-2">
        <NSpace>
          <NButton
            v-if="post"
            secondary
            type="info"
            :disabled="saving"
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
            :disabled="saving"
            @click="emit('publish', post.id, 'channel')"
          >
            <template #icon>
              <i class="fa-solid fa-paper-plane" />
            </template>
            Publish
          </NButton>
        </NSpace>

        <NSpace>
          <NButton :disabled="saving" @click="emit('update:show', false)">Cancel</NButton>
          <NButton
            type="primary"
            :loading="saving"
            :disabled="!title.trim() || !content.trim()"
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
