<script setup lang="ts">
import { ref } from 'vue'
import { NAlert, NButton, NCard, NForm, NFormItem, NInput } from 'naive-ui'

defineProps<{
  loading: boolean
  error: string | null
  isDark: boolean
}>()

const emit = defineEmits<{
  (e: 'submit', login: string, password: string): void
  (e: 'toggle-theme'): void
}>()

const login = ref('')
const password = ref('')

function handleSubmit() {
  if (!login.value.trim() || !password.value) return
  emit('submit', login.value.trim(), password.value)
}
</script>

<template>
  <div class="min-h-screen login-backdrop flex items-center justify-center p-4 relative">
    <div style="position: absolute; top: 16px; right: 16px;">
      <NButton size="small" secondary @click="emit('toggle-theme')">
        <template #icon>
          <i :class="isDark ? 'fa-solid fa-sun' : 'fa-solid fa-moon'" />
        </template>
        {{ isDark ? 'Light' : 'Dark' }}
      </NButton>
    </div>

    <NCard class="w-full max-w-md" size="large" :bordered="true">
      <div class="text-center space-y-2 mb-6">
        <div class="flex justify-center">
          <div class="brand-badge brand-badge-lg">
            <i class="fa-solid fa-headphones" />
          </div>
        </div>
        <h1 class="text-xl font-bold tracking-tight" style="margin: 8px 0 2px;">
          UA Music Studio
        </h1>
        <p class="text-xs opacity-70" style="margin: 0;">
          Sign in with your team account to manage posts, media, and Telegram publishing.
        </p>
      </div>

      <NAlert v-if="error" type="error" class="mb-4" :show-icon="true">
        {{ error }}
      </NAlert>

      <NForm label-placement="top" @submit.prevent="handleSubmit">
        <NFormItem label="Login" required>
          <NInput
            v-model:value="login"
            size="large"
            placeholder="admin"
            autocomplete="username"
            @keyup.enter="handleSubmit"
          />
        </NFormItem>

        <NFormItem label="Password" required>
          <NInput
            v-model:value="password"
            size="large"
            type="password"
            show-password-on="click"
            placeholder="Enter password"
            autocomplete="current-password"
            @keyup.enter="handleSubmit"
          />
        </NFormItem>

        <NButton
          type="primary"
          block
          size="large"
          :loading="loading"
          :disabled="!login.trim() || !password"
          @click="handleSubmit"
        >
          <template #icon>
            <i class="fa-solid fa-right-to-bracket" />
          </template>
          Sign In
        </NButton>
      </NForm>
    </NCard>
  </div>
</template>
