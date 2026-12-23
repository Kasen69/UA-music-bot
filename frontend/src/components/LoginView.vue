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
  <div class="min-h-screen flex items-center justify-center p-4">
    <NCard class="w-full max-w-md" size="large">
      <div class="flex items-center justify-between mb-6">
        <div class="flex items-center gap-2.5">
          <i class="fa-solid fa-headphones text-lg" />
          <span class="text-lg font-bold">UA Music</span>
        </div>
        <NButton size="tiny" quaternary @click="emit('toggle-theme')">
          <template #icon>
            <i :class="isDark ? 'fa-solid fa-sun' : 'fa-solid fa-moon'" />
          </template>
        </NButton>
      </div>

      <NAlert v-if="error" type="error" class="mb-4" :show-icon="true">
        {{ error }}
      </NAlert>

      <NForm label-placement="top" @submit.prevent="handleSubmit">
        <NFormItem label="Login" required>
          <NInput
            v-model:value="login"
            placeholder="admin"
            autocomplete="username"
            @keyup.enter="handleSubmit"
          />
        </NFormItem>

        <NFormItem label="Password" required>
          <NInput
            v-model:value="password"
            type="password"
            show-password-on="click"
            placeholder="Password"
            autocomplete="current-password"
            @keyup.enter="handleSubmit"
          />
        </NFormItem>

        <NButton
          type="primary"
          block
          :loading="loading"
          :disabled="!login.trim() || !password"
          @click="handleSubmit"
        >
          Sign In
        </NButton>
      </NForm>
    </NCard>
  </div>
</template>
