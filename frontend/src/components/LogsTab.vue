<script setup lang="ts">
import { computed, h, ref } from 'vue'
import {
  NButton,
  NCard,
  NDataTable,
  NInput,
  NPopconfirm,
  NSelect,
  NSpace,
  NTag,
  type DataTableColumns,
} from 'naive-ui'
import type { LogCategory, LogEntry, LogLevel } from '../types/post'

const props = defineProps<{
  logs: LogEntry[]
  loading: boolean
}>()

const emit = defineEmits<{
  (e: 'refresh'): void
  (e: 'clear'): void
}>()

const searchQuery = ref('')
const levelFilter = ref<'all' | LogLevel>('all')
const categoryFilter = ref<'all' | LogCategory>('all')

const levelOptions = [
  { label: 'All Levels', value: 'all' },
  { label: 'Success', value: 'success' },
  { label: 'Info', value: 'info' },
  { label: 'Warning', value: 'warning' },
  { label: 'Error', value: 'error' },
]

const categoryOptions = [
  { label: 'All Categories', value: 'all' },
  { label: 'Telegram', value: 'telegram' },
  { label: 'Post', value: 'post' },
  { label: 'Audio', value: 'audio' },
  { label: 'AI', value: 'ai' },
  { label: 'Auth', value: 'auth' },
  { label: 'System', value: 'system' },
]

function levelTagType(level: LogLevel): 'info' | 'success' | 'warning' | 'error' {
  switch (level) {
    case 'success':
      return 'success'
    case 'warning':
      return 'warning'
    case 'error':
      return 'error'
    default:
      return 'info'
  }
}

function formatTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString()
  } catch {
    return iso
  }
}

const filteredLogs = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return props.logs.filter((entry) => {
    if (levelFilter.value !== 'all' && entry.level !== levelFilter.value) {
      return false
    }
    if (categoryFilter.value !== 'all' && entry.category !== categoryFilter.value) {
      return false
    }
    if (!q) return true
    const haystack = [
      entry.user,
      entry.action,
      entry.message,
      entry.category,
      entry.post_id || '',
    ]
      .join(' ')
      .toLowerCase()
    return haystack.includes(q)
  })
})

const columns: DataTableColumns<LogEntry> = [
  {
    title: 'Time',
    key: 'timestamp',
    width: 185,
    sorter: (a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime(),
    render(row) {
      return h('span', { class: 'font-mono text-xs whitespace-nowrap' }, formatTime(row.timestamp))
    },
  },
  {
    title: 'User',
    key: 'user',
    width: 160,
    sorter: (a, b) => a.user.localeCompare(b.user),
    render(row) {
      return h(
        NTag,
        { size: 'small', bordered: false, type: row.user === 'Telegram Sync' ? 'warning' : 'default' },
        {
          default: () =>
            h('span', { class: 'inline-flex items-center gap-1.5' }, [
              h('i', {
                class:
                  row.user === 'Telegram Sync'
                    ? 'fa-brands fa-telegram text-xs'
                    : 'fa-solid fa-user text-xs',
              }),
              row.user,
            ]),
        },
      )
    },
  },
  {
    title: 'Action',
    key: 'action',
    minWidth: 320,
    render(row) {
      return h('div', { class: 'space-y-1' }, [
        h('div', { class: 'flex flex-wrap items-center gap-2' }, [
          h(
            NTag,
            { size: 'tiny', type: levelTagType(row.level), bordered: false },
            { default: () => row.action },
          ),
          h(
            NTag,
            { size: 'tiny', bordered: true },
            { default: () => row.category.toUpperCase() },
          ),
          row.post_id
            ? h('span', { class: 'font-mono text-xs opacity-60' }, row.post_id)
            : null,
        ]),
        h('div', { class: 'text-sm leading-snug' }, row.message),
      ])
    },
  },
  {
    title: 'Level',
    key: 'level',
    width: 100,
    render(row) {
      return h(
        NTag,
        { size: 'small', type: levelTagType(row.level), class: 'uppercase' },
        { default: () => row.level },
      )
    },
  },
]
</script>

<template>
  <div class="space-y-4">
    <NCard title="Activity Logs">
      <template #header-extra>
        <NSpace size="small">
          <NButton size="small" secondary :loading="loading" @click="emit('refresh')">
            <template #icon>
              <i class="fa-solid fa-rotate" />
            </template>
            Refresh
          </NButton>
          <NPopconfirm @positive-click="emit('clear')">
            <template #trigger>
              <NButton size="small" type="error" secondary :disabled="logs.length === 0">
                <template #icon>
                  <i class="fa-solid fa-trash" />
                </template>
                Clear Logs
              </NButton>
            </template>
            Clear all activity logs?
          </NPopconfirm>
        </NSpace>
      </template>

      <div class="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center">
        <NInput
          v-model:value="searchQuery"
          clearable
          size="small"
          placeholder="Search by user, action, message, or post ID..."
          class="sm:flex-1"
        />
        <NSelect
          v-model:value="categoryFilter"
          size="small"
          :options="categoryOptions"
          class="sm:w-44"
        />
        <NSelect
          v-model:value="levelFilter"
          size="small"
          :options="levelOptions"
          class="sm:w-40"
        />
      </div>

      <NDataTable
        :columns="columns"
        :data="filteredLogs"
        :loading="loading"
        :row-key="(row: LogEntry) => row.id"
        :pagination="{ pageSize: 15 }"
        :scroll-x="760"
        size="small"
        striped
      />
    </NCard>
  </div>
</template>
