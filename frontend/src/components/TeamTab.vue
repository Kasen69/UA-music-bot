<script setup lang="ts">
import { computed, h, ref } from 'vue'
import {
  NButton,
  NCard,
  NDataTable,
  NDescriptions,
  NDescriptionsItem,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NPopconfirm,
  NSelect,
  NSpace,
  NTag,
  type DataTableColumns,
} from 'naive-ui'
import type { UserCreatePayload, UserPublic, UserRole, UserUpdatePayload } from '../types/post'

const props = defineProps<{
  currentUser: UserPublic
  users: UserPublic[]
  loading: boolean
  saving: boolean
}>()

const emit = defineEmits<{
  (e: 'refresh'): void
  (e: 'create-user', payload: UserCreatePayload): void
  (e: 'update-user', userId: number, payload: UserUpdatePayload): void
  (e: 'delete-user', userId: number): void
  (e: 'change-password', currentPassword: string, newPassword: string): void
}>()

const isAdmin = computed(() => props.currentUser.role === 'admin')

// Own password change
const currentPassword = ref('')
const newPassword = ref('')

// Create user modal
const showCreateModal = ref(false)
const newLogin = ref('')
const newUsername = ref('')
const newUserPassword = ref('')
const newRole = ref<UserRole>('editor')

// Reset password modal
const resetTargetUser = ref<UserPublic | null>(null)
const resetPasswordValue = ref('')

const roleOptions = [
  { label: 'Editor', value: 'editor' },
  { label: 'Admin', value: 'admin' },
]

function submitPasswordChange() {
  if (!currentPassword.value || newPassword.value.length < 4) return
  emit('change-password', currentPassword.value, newPassword.value)
  currentPassword.value = ''
  newPassword.value = ''
}

function submitCreateUser() {
  if (newLogin.value.trim().length < 2 || !newUsername.value.trim() || newUserPassword.value.length < 4) {
    return
  }
  emit('create-user', {
    login: newLogin.value.trim(),
    username: newUsername.value.trim(),
    password: newUserPassword.value,
    role: newRole.value,
  })
  showCreateModal.value = false
  newLogin.value = ''
  newUsername.value = ''
  newUserPassword.value = ''
  newRole.value = 'editor'
}

function submitResetPassword() {
  if (!resetTargetUser.value || resetPasswordValue.value.length < 4) return
  emit('update-user', resetTargetUser.value.id, { new_password: resetPasswordValue.value })
  resetTargetUser.value = null
  resetPasswordValue.value = ''
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString()
  } catch {
    return iso
  }
}

const columns = computed<DataTableColumns<UserPublic>>(() => [
  {
    title: 'Username',
    key: 'username',
    render(row) {
      return h('span', { class: 'font-medium' }, row.username)
    },
  },
  {
    title: 'Login',
    key: 'login',
    render(row) {
      return h('span', { class: 'font-mono text-xs' }, row.login)
    },
  },
  {
    title: 'Role',
    key: 'role',
    width: 110,
    render(row) {
      return h(
        NTag,
        { size: 'small', type: row.role === 'admin' ? 'info' : 'default', class: 'uppercase' },
        { default: () => row.role },
      )
    },
  },
  {
    title: 'Status',
    key: 'is_active',
    width: 110,
    render(row) {
      return h(
        NTag,
        { size: 'small', type: row.is_active ? 'success' : 'error' },
        { default: () => (row.is_active ? 'Active' : 'Disabled') },
      )
    },
  },
  {
    title: 'Created',
    key: 'created_at',
    width: 180,
    render(row) {
      return h('span', { class: 'text-xs opacity-75' }, formatDate(row.created_at))
    },
  },
  {
    title: 'Actions',
    key: 'actions',
    width: 240,
    render(row) {
      const isSelf = row.id === props.currentUser.id
      return h(
        NSpace,
        { size: 'small' },
        {
          default: () => [
            h(
              NButton,
              {
                size: 'tiny',
                secondary: true,
                onClick: () => {
                  resetTargetUser.value = row
                  resetPasswordValue.value = ''
                },
              },
              { default: () => 'Password' },
            ),
            !isSelf
              ? h(
                  NButton,
                  {
                    size: 'tiny',
                    secondary: true,
                    type: row.is_active ? 'warning' : 'success',
                    onClick: () =>
                      emit('update-user', row.id, { is_active: !row.is_active }),
                  },
                  { default: () => (row.is_active ? 'Disable' : 'Enable') },
                )
              : null,
            !isSelf
              ? h(
                  NPopconfirm,
                  { onPositiveClick: () => emit('delete-user', row.id) },
                  {
                    trigger: () =>
                      h(
                        NButton,
                        { size: 'tiny', type: 'error', quaternary: true },
                        { default: () => 'Delete' },
                      ),
                    default: () => `Delete team member ${row.username}?`,
                  },
                )
              : null,
          ],
        },
      )
    },
  },
])
</script>

<template>
  <div class="space-y-6">
    <NCard title="My Account">
      <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <NDescriptions bordered :column="1" label-placement="left" size="small">
          <NDescriptionsItem label="Username">
            {{ currentUser.username }}
          </NDescriptionsItem>
          <NDescriptionsItem label="Login">
            <span class="font-mono">{{ currentUser.login }}</span>
          </NDescriptionsItem>
          <NDescriptionsItem label="Role">
            <NTag size="small" :type="isAdmin ? 'info' : 'default'" class="uppercase">
              {{ currentUser.role }}
            </NTag>
          </NDescriptionsItem>
        </NDescriptions>

        <NForm label-placement="top" size="small">
          <NFormItem label="Current Password">
            <NInput
              v-model:value="currentPassword"
              type="password"
              show-password-on="click"
              placeholder="Current password"
            />
          </NFormItem>
          <NFormItem label="New Password (min 4 chars)">
            <NInput
              v-model:value="newPassword"
              type="password"
              show-password-on="click"
              placeholder="New password"
            />
          </NFormItem>
          <NButton
            type="primary"
            secondary
            size="small"
            :loading="saving"
            :disabled="!currentPassword || newPassword.length < 4"
            @click="submitPasswordChange"
          >
            Update My Password
          </NButton>
        </NForm>
      </div>
    </NCard>

    <NCard v-if="isAdmin" title="Team Members">
      <template #header-extra>
        <NSpace size="small">
          <NButton size="small" secondary :loading="loading" @click="emit('refresh')">
            <template #icon>
              <i class="fa-solid fa-rotate" />
            </template>
            Refresh
          </NButton>
          <NButton size="small" type="primary" @click="showCreateModal = true">
            <template #icon>
              <i class="fa-solid fa-user-plus" />
            </template>
            Add Member
          </NButton>
        </NSpace>
      </template>

      <NDataTable
        :columns="columns"
        :data="users"
        :loading="loading"
        :row-key="(row: UserPublic) => row.id"
        :scroll-x="720"
        size="small"
        striped
      />
    </NCard>

    <!-- Add Team Member Modal -->
    <NModal
      v-model:show="showCreateModal"
      preset="card"
      title="Add Team Member"
      style="width: min(460px, 94vw)"
    >
      <NForm label-placement="top">
        <NFormItem label="Login (used to sign in)" required>
          <NInput v-model:value="newLogin" placeholder="e.g. vovakiriliuk" />
        </NFormItem>
        <NFormItem label="Display / Telegram Username" required>
          <NInput v-model:value="newUsername" placeholder="e.g. @vovakiriliuk" />
        </NFormItem>
        <NFormItem label="Password (min 4 chars)" required>
          <NInput
            v-model:value="newUserPassword"
            type="password"
            show-password-on="click"
            placeholder="Initial password"
          />
        </NFormItem>
        <NFormItem label="Role">
          <NSelect v-model:value="newRole" :options="roleOptions" />
        </NFormItem>
      </NForm>

      <template #footer>
        <NSpace justify="end">
          <NButton @click="showCreateModal = false">Cancel</NButton>
          <NButton
            type="primary"
            :loading="saving"
            :disabled="newLogin.trim().length < 2 || !newUsername.trim() || newUserPassword.length < 4"
            @click="submitCreateUser"
          >
            Create Account
          </NButton>
        </NSpace>
      </template>
    </NModal>

    <!-- Reset Password Modal -->
    <NModal
      :show="Boolean(resetTargetUser)"
      preset="card"
      :title="`Reset Password: ${resetTargetUser?.username || ''}`"
      style="width: min(420px, 94vw)"
      @update:show="(v) => { if (!v) resetTargetUser = null }"
    >
      <NForm label-placement="top">
        <NFormItem label="New Password (min 4 chars)" required>
          <NInput
            v-model:value="resetPasswordValue"
            type="password"
            show-password-on="click"
            placeholder="Enter new password"
          />
        </NFormItem>
      </NForm>

      <template #footer>
        <NSpace justify="end">
          <NButton @click="resetTargetUser = null">Cancel</NButton>
          <NButton
            type="primary"
            :loading="saving"
            :disabled="resetPasswordValue.length < 4"
            @click="submitResetPassword"
          >
            Save Password
          </NButton>
        </NSpace>
      </template>
    </NModal>
  </div>
</template>
