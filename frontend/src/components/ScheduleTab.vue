<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  NButton,
  NCard,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NPopconfirm,
  NSelect,
  NSpace,
  NSwitch,
  NTag,
} from 'naive-ui'
import type { PostItem, PostType, PostUpdatePayload } from '../types/post'
import {
  DEFAULT_PUBLISH_TIME,
  combineLocalDateAndTimeToIso,
  formatScheduledBadge,
  getScheduleWeeks,
  isoToLocalDateKey,
  type ScheduleSlot,
} from '../utils/schedule'

const props = defineProps<{
  posts: PostItem[]
  saving: boolean
  busyPostId: string | null
  runningAutoPublish: boolean
}>()

const emit = defineEmits<{
  (e: 'update-schedule', postId: string, payload: PostUpdatePayload): void
  (e: 'edit', post: PostItem): void
  (e: 'publish', postId: string, target: 'channel' | 'manager'): void
  (e: 'run-scheduled'): void
  (e: 'create-for-slot', slotIso: string, postType: PostType): void
}>()

const weekOffset = ref(0)
const currentWeek = computed(() => getScheduleWeeks(weekOffset.value, 1)[0]!)

const assignSlot = ref<ScheduleSlot | null>(null)
const assignPostId = ref<string | null>(null)
const assignTime = ref(DEFAULT_PUBLISH_TIME)
const assignAutoPublish = ref(true)

const postsByDate = computed(() => {
  const map: Record<string, PostItem[]> = {}
  for (const post of props.posts) {
    const key = isoToLocalDateKey(post.scheduled_at)
    if (!key) continue
    if (!map[key]) map[key] = []
    map[key]!.push(post)
  }
  return map
})

const assignablePostOptions = computed(() =>
  props.posts
    .filter((p) => p.status !== 'published')
    .map((p) => {
      const sched = formatScheduledBadge(p.scheduled_at)
      return {
        label: `${p.title} [${p.status.toUpperCase()}]${sched ? ` (${sched})` : ''}`,
        value: p.id,
      }
    }),
)

function openAssignModal(slot: ScheduleSlot) {
  assignSlot.value = slot
  assignPostId.value = null
  assignTime.value = DEFAULT_PUBLISH_TIME
  assignAutoPublish.value = true
}

function confirmAssign() {
  if (!assignSlot.value || !assignPostId.value) return
  const iso = combineLocalDateAndTimeToIso(assignSlot.value.dateKey, assignTime.value)
  if (!iso) return

  emit('update-schedule', assignPostId.value, {
    scheduled_at: iso,
    post_type: assignSlot.value.postType,
    auto_publish: assignAutoPublish.value,
  })
  assignSlot.value = null
}

function clearPostSchedule(postId: string) {
  emit('update-schedule', postId, { clear_schedule: true })
}

function toggleAutoPublish(post: PostItem, enabled: boolean) {
  emit('update-schedule', post.id, { auto_publish: enabled })
}

function statusTagType(status: PostItem['status']): 'default' | 'info' | 'success' | 'warning' {
  switch (status) {
    case 'published':
      return 'success'
    case 'approved':
      return 'info'
    case 'reviewed':
      return 'warning'
    default:
      return 'default'
  }
}
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2">
        <NButton size="small" secondary @click="weekOffset -= 1">
          <template #icon>
            <i class="fa-solid fa-chevron-left" />
          </template>
        </NButton>
        <NButton size="small" secondary :disabled="weekOffset === 0" @click="weekOffset = 0">
          {{ currentWeek.label }}
        </NButton>
        <NButton size="small" secondary @click="weekOffset += 1">
          <template #icon>
            <i class="fa-solid fa-chevron-right" />
          </template>
        </NButton>
      </div>

      <NButton
        size="small"
        secondary
        :loading="runningAutoPublish"
        @click="emit('run-scheduled')"
      >
        <template #icon>
          <i class="fa-solid fa-bolt" />
        </template>
        Run Due Auto-Publish
      </NButton>
    </div>

    <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
      <NCard
        v-for="slot in currentWeek.slots"
        :key="slot.dateKey"
        size="small"
      >
        <template #header>
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-2">
              <span class="font-semibold">{{ slot.dayFull }}</span>
              <span class="text-xs opacity-70">{{ slot.dateDisplay }}</span>
              <NTag v-if="slot.isToday" size="tiny" type="success">Today</NTag>
            </div>
            <NTag size="tiny" :type="slot.isSaturday ? 'warning' : 'info'" :bordered="false">
              {{ slot.isSaturday ? 'Interactive' : 'Music' }}
            </NTag>
          </div>
        </template>

        <div
          v-if="!postsByDate[slot.dateKey]?.length"
          class="py-4 text-center space-y-3"
        >
          <div class="text-xs opacity-65">No post scheduled (18:00)</div>
          <NSpace justify="center" size="small">
            <NButton size="small" secondary @click="openAssignModal(slot)">
              Assign Existing
            </NButton>
            <NButton
              size="small"
              type="primary"
              secondary
              @click="emit('create-for-slot', slot.defaultIso, slot.postType)"
            >
              + New Post
            </NButton>
          </NSpace>
        </div>

        <div v-else class="space-y-3">
          <div
            v-for="post in postsByDate[slot.dateKey] || []"
            :key="post.id"
            class="space-y-2.5"
          >
            <div class="flex items-start justify-between gap-2">
              <span class="font-medium leading-snug">{{ post.title }}</span>
              <NTag :type="statusTagType(post.status)" size="small" class="uppercase shrink-0">
                {{ post.status }}
              </NTag>
            </div>

            <div class="flex flex-wrap items-center justify-between gap-2 text-xs opacity-75">
              <span>
                <i class="fa-regular fa-clock mr-1.5" />
                {{ formatScheduledBadge(post.scheduled_at) }}
              </span>
              <div v-if="post.status !== 'published'" class="flex items-center gap-1.5">
                <span>Auto-publish</span>
                <NSwitch
                  size="small"
                  :value="Boolean(post.auto_publish)"
                  :disabled="saving"
                  @update:value="(val: boolean) => toggleAutoPublish(post, val)"
                />
              </div>
            </div>

            <NSpace size="small">
              <NButton size="small" secondary @click="emit('edit', post)">Edit</NButton>
              <NPopconfirm
                v-if="post.status !== 'published'"
                @positive-click="emit('publish', post.id, 'channel')"
              >
                <template #trigger>
                  <NButton
                    size="small"
                    type="success"
                    secondary
                    :loading="busyPostId === post.id"
                  >
                    Publish
                  </NButton>
                </template>
                Publish "{{ post.title }}" now?
              </NPopconfirm>
              <NButton
                v-if="post.status !== 'published'"
                size="small"
                quaternary
                type="error"
                @click="clearPostSchedule(post.id)"
              >
                Remove
              </NButton>
            </NSpace>
          </div>
        </div>
      </NCard>
    </div>

    <NModal
      :show="Boolean(assignSlot)"
      preset="card"
      :title="`${assignSlot?.dayFull || ''} (${assignSlot?.dateDisplay || ''})`"
      style="width: min(460px, 94vw)"
      @update:show="(v) => { if (!v) assignSlot = null }"
    >
      <NForm label-placement="top">
        <NFormItem label="Post" required>
          <NSelect
            v-model:value="assignPostId"
            filterable
            :options="assignablePostOptions"
            placeholder="Select a post..."
          />
        </NFormItem>

        <div class="grid grid-cols-2 gap-4">
          <NFormItem label="Time (HH:MM)">
            <NInput v-model:value="assignTime" placeholder="18:00" />
          </NFormItem>

          <NFormItem label="Auto-Publish">
            <NSwitch v-model:value="assignAutoPublish" />
          </NFormItem>
        </div>
      </NForm>

      <template #footer>
        <NSpace justify="end">
          <NButton @click="assignSlot = null">Cancel</NButton>
          <NButton
            type="primary"
            :loading="saving"
            :disabled="!assignPostId"
            @click="confirmAssign"
          >
            Save
          </NButton>
        </NSpace>
      </template>
    </NModal>
  </div>
</template>
