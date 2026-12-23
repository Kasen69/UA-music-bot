<script setup lang="ts">
import { ref } from 'vue'
import { NAlert, NButton, NCard, NForm, NFormItem, NInput } from 'naive-ui'

defineProps<{
  loading: boolean
  error: string | null
}>()

const emit = defineEmits<{
  (e: 'submit', login: string, password: string): void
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
      <div class="text-center space-y-2 mb-6">
        <div class="text-3xl">
          <i class="fa-solid fa-headphones" />
        </div>
        <h1 class="text-xl font-bold">UA Music — Team Studio</h1>
        <p class="text-xs opacity-70">Sign in with your team credentials to manage posts and Telegram publishing.</p>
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
