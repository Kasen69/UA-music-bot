<script setup lang="ts">
import { computed, defineComponent, h, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  NButton,
  NConfigProvider,
  NLayout,
  NLayoutContent,
  NLayoutSider,
  NMenu,
  NMessageProvider,
  NSpace,
  NSpin,
  NTag,
  darkTheme,
  useMessage,
  type MenuOption,
} from 'naive-ui'
import {
  approvePost,
  changeOwnPassword,
  clearAuthToken,
  clearLogs,
  createPost,
  createTeamUser,
  deletePost,
  deletePostAudio,
  deletePostImage,
  deletePostImageById,
  deleteTeamUser,
  fetchCurrentUser,
  fetchHealth,
  fetchLogs,
  fetchPosts,
  fetchTeamUsers,
  fetchTelegramStatus,
  generateImagePost,
  generateSongPost,
  getAuthToken,
  loginUser,
  logoutUser,
  publishPost,
  setAuthToken,
  setUnauthorizedHandler,
  syncTelegramPosts,
  updatePost,
  updateTeamUser,
  uploadPostAudio,
  uploadPostImages,
} from './api/client'
import AiStudioTab from './components/AiStudioTab.vue'
import CreatePostTab from './components/CreatePostTab.vue'
import EditPostModal from './components/EditPostModal.vue'
import LoginView from './components/LoginView.vue'
import LogsTab from './components/LogsTab.vue'
import MusicPostTab from './components/MusicPostTab.vue'
import PostsListTab from './components/PostsListTab.vue'
import TeamTab from './components/TeamTab.vue'
import TelegramBotTab from './components/TelegramBotTab.vue'
import type {
  LogEntry,
  PostCreatePayload,
  PostItem,
  PostUpdatePayload,
  TelegramStatus,
  UserCreatePayload,
  UserPublic,
  UserUpdatePayload,
} from './types/post'

type TabKey = 'posts' | 'create' | 'ai' | 'music' | 'telegram' | 'logs' | 'team'

const DashboardShell = defineComponent({
  name: 'DashboardShell',
  setup() {
    const message = useMessage()
    const isDark = ref(true)
    const collapsed = ref(false)
    const activeTab = ref<TabKey>('posts')

    // Auth state
    const authChecked = ref(false)
    const currentUser = ref<UserPublic | null>(null)
    const loginLoading = ref(false)
    const loginError = ref<string | null>(null)

    const teamUsers = ref<UserPublic[]>([])
    const loadingTeam = ref(false)
    const savingTeam = ref(false)

    const POSTS_CACHE_KEY = 'ua_music_posts_cache_v1'

    function loadCachedPosts(): PostItem[] {
      try {
        const raw = window.localStorage.getItem(POSTS_CACHE_KEY)
        if (!raw) return []
        const parsed = JSON.parse(raw)
        return Array.isArray(parsed) ? (parsed as PostItem[]) : []
      } catch {
        return []
      }
    }

    function saveCachedPosts(items: PostItem[]): void {
      try {
        window.localStorage.setItem(POSTS_CACHE_KEY, JSON.stringify(items))
      } catch {
        // ignore storage errors
      }
    }

    function clearCachedPosts(): void {
      try {
        window.localStorage.removeItem(POSTS_CACHE_KEY)
      } catch {
        // ignore storage errors
      }
    }

    const posts = ref<PostItem[]>(loadCachedPosts())
    const loadingPosts = ref(false)
    const savingPost = ref(false)
    const imageBusy = ref(false)
    const audioBusy = ref(false)
    const aiLoading = ref(false)
    const busyPostId = ref<string | null>(null)
    const lastAiPost = ref<PostItem | null>(null)

    const apiOnline = ref(false)
    const telegramStatus = ref<TelegramStatus | null>(null)
    const loadingTgStatus = ref(false)
    const syncingTelegram = ref(false)

    const logs = ref<LogEntry[]>([])
    const loadingLogs = ref(false)

    const editingPost = ref<PostItem | null>(null)
    const showEditModal = ref(false)
    const createTabRef = ref<InstanceType<typeof CreatePostTab> | null>(null)
    const musicTabRef = ref<InstanceType<typeof MusicPostTab> | null>(null)

    let syncTimer: ReturnType<typeof setInterval> | null = null
    let reconnectTimer: ReturnType<typeof setInterval> | null = null

    const channelUsername = computed(
      () => telegramStatus.value?.channel_username || '@testautobotua',
    )

    const tabMeta = computed<Record<TabKey, { title: string; subtitle: string }>>(() => ({
      posts: {
        title: 'All Posts',
        subtitle: `Manage drafts, approved posts, and live publications for ${channelUsername.value}`,
      },
      create: {
        title: 'Create Post',
        subtitle: 'Write a post with multi-photo album and next-message music track (draft auto-saved)',
      },
      ai: {
        title: 'Create with AI',
        subtitle: 'Generate Ukrainian music posts from YouTube tracks or album artwork using Gemini AI',
      },
      music: {
        title: 'Music Post',
        subtitle: 'Update an existing draft or compose a full music release post with photo album and audio',
      },
      telegram: {
        title: 'Telegram Bot',
        subtitle: `Bot status, channel sync, and ready-to-publish queue for ${channelUsername.value}`,
      },
      logs: {
        title: 'Activity Logs',
        subtitle: 'Audit history of all team actions across Web Studio, Telegram Bot, and auto-sync',
      },
      team: {
        title: currentUser.value?.role === 'admin' ? 'Team & Access' : 'My Account',
        subtitle:
          currentUser.value?.role === 'admin'
            ? 'Manage team logins, roles, passwords, and your own account'
            : 'View your profile and update your password',
      },
    }))

    const menuOptions = computed<MenuOption[]>(() => [
      {
        label: `All Posts (${posts.value.length})`,
        key: 'posts',
        icon: () => h('i', { class: 'fa-solid fa-list' }),
      },
      {
        label: 'Create Post',
        key: 'create',
        icon: () => h('i', { class: 'fa-solid fa-plus' }),
      },
      {
        label: 'Create with AI',
        key: 'ai',
        icon: () => h('i', { class: 'fa-solid fa-wand-magic-sparkles' }),
      },
      {
        label: 'Music Post',
        key: 'music',
        icon: () => h('i', { class: 'fa-solid fa-music' }),
      },
      {
        label: 'Telegram Bot',
        key: 'telegram',
        icon: () => h('i', { class: 'fa-brands fa-telegram' }),
      },
      {
        label: 'Logs',
        key: 'logs',
        icon: () => h('i', { class: 'fa-solid fa-table-list' }),
      },
      {
        label: currentUser.value?.role === 'admin' ? 'Team' : 'Account',
        key: 'team',
        icon: () => h('i', { class: 'fa-solid fa-users' }),
      },
    ])

    function resetSessionState() {
      currentUser.value = null
      posts.value = []
      logs.value = []
      teamUsers.value = []
      telegramStatus.value = null
      editingPost.value = null
      showEditModal.value = false
      clearCachedPosts()
    }

    async function loadTeam() {
      if (currentUser.value?.role !== 'admin') return
      loadingTeam.value = true
      try {
        teamUsers.value = await fetchTeamUsers()
      } catch (err) {
        if (activeTab.value === 'team') {
          message.error(err instanceof Error ? err.message : 'Failed to load team')
        }
      } finally {
        loadingTeam.value = false
      }
    }

    async function loadHealthAndTelegram() {
      loadingTgStatus.value = true
      try {
        await fetchHealth()
        apiOnline.value = true
      } catch {
        apiOnline.value = false
      }
      if (!currentUser.value) {
        loadingTgStatus.value = false
        return
      }
      try {
        telegramStatus.value = await fetchTelegramStatus()
      } catch {
        telegramStatus.value = null
      } finally {
        loadingTgStatus.value = false
      }
    }

    async function loadLogs() {
      if (!currentUser.value) return
      loadingLogs.value = true
      try {
        logs.value = await fetchLogs()
      } catch (err) {
        if (activeTab.value === 'logs') {
          message.error(err instanceof Error ? err.message : 'Failed to load logs')
        }
      } finally {
        loadingLogs.value = false
      }
    }

    async function handleClearLogs() {
      try {
        await clearLogs()
        message.success('Logs cleared')
        await loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to clear logs')
      }
    }

    async function handleSyncTelegram(silent = false) {
      if (syncingTelegram.value || !currentUser.value) return
      syncingTelegram.value = true
      try {
        const res = await syncTelegramPosts()
        posts.value = res.posts
        saveCachedPosts(res.posts)
        if (editingPost.value) {
          const fresh = res.posts.find((p) => p.id === editingPost.value?.id)
          if (fresh) editingPost.value = fresh
        }
        if (res.reverted_count > 0) {
          message.warning(
            `${res.reverted_count} post(s) deleted in Telegram — moved back to Draft`,
          )
          void loadLogs()
        } else if (!silent) {
          message.info(
            res.checked > 0
              ? `Checked ${res.checked} published post(s) — all still in Telegram`
              : 'No published posts to check',
          )
        }
      } catch (err) {
        if (!silent) {
          message.error(err instanceof Error ? err.message : 'Failed to sync with Telegram')
        }
      } finally {
        syncingTelegram.value = false
      }
    }

    async function loadPosts(alsoSync = false) {
      if (!currentUser.value) return
      loadingPosts.value = true
      try {
        const fetched = await fetchPosts()
        posts.value = fetched
        saveCachedPosts(fetched)
        apiOnline.value = true
        if (alsoSync && posts.value.some((p) => p.status === 'published')) {
          await handleSyncTelegram(true)
        }
      } catch (err) {
        apiOnline.value = false
        message.error(err instanceof Error ? err.message : 'Failed to load posts')
      } finally {
        loadingPosts.value = false
      }
    }

    async function hydrateAuthenticatedData() {
      await Promise.all([loadHealthAndTelegram(), loadPosts(true), loadLogs(), loadTeam()])
    }

    async function handleLogin(login: string, password: string) {
      loginLoading.value = true
      loginError.value = null
      try {
        const res = await loginUser(login, password)
        setAuthToken(res.access_token)
        currentUser.value = res.user
        apiOnline.value = true
        message.success(`Welcome, ${res.user.username}`)
        await hydrateAuthenticatedData()
      } catch (err) {
        loginError.value = err instanceof Error ? err.message : 'Sign in failed'
      } finally {
        loginLoading.value = false
      }
    }

    async function handleLogout() {
      try {
        await logoutUser()
      } catch {
        // ignore network errors during logout
      } finally {
        clearAuthToken()
        resetSessionState()
        message.info('Signed out')
      }
    }

    async function handleChangePassword(currentPassword: string, newPassword: string) {
      savingTeam.value = true
      try {
        await changeOwnPassword(currentPassword, newPassword)
        message.success('Password updated')
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to update password')
      } finally {
        savingTeam.value = false
      }
    }

    async function handleCreateTeamUser(payload: UserCreatePayload) {
      savingTeam.value = true
      try {
        const created = await createTeamUser(payload)
        teamUsers.value = [...teamUsers.value, created]
        message.success(`Added ${created.username}`)
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to create user')
      } finally {
        savingTeam.value = false
      }
    }

    async function handleUpdateTeamUser(userId: number, payload: UserUpdatePayload) {
      savingTeam.value = true
      try {
        const updated = await updateTeamUser(userId, payload)
        teamUsers.value = teamUsers.value.map((u) => (u.id === updated.id ? updated : u))
        message.success(`Updated ${updated.username}`)
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to update user')
      } finally {
        savingTeam.value = false
      }
    }

    async function handleDeleteTeamUser(userId: number) {
      savingTeam.value = true
      try {
        await deleteTeamUser(userId)
        teamUsers.value = teamUsers.value.filter((u) => u.id !== userId)
        message.success('Team member deleted')
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to delete user')
      } finally {
        savingTeam.value = false
      }
    }

    function formatPublishToast(
      res: { chat_id: string; has_image?: boolean; image_count?: number; has_audio?: boolean },
      target: 'channel' | 'manager',
    ): string {
      const parts: string[] = []
      const imgCount = res.image_count ?? (res.has_image ? 1 : 0)
      if (imgCount > 1) parts.push(`${imgCount} photos album`)
      else if (imgCount === 1) parts.push('photo')
      if (res.has_audio) parts.push('music (next msg)')
      const suffix = parts.length ? ` with ${parts.join(' + ')}` : ''
      return target === 'channel'
        ? `Published${suffix} to ${res.chat_id}`
        : `Sent${suffix} to manager (${res.chat_id})`
    }

    function replacePostInState(updated: PostItem) {
      posts.value = posts.value.map((p) => (p.id === updated.id ? updated : p))
      saveCachedPosts(posts.value)
      if (lastAiPost.value?.id === updated.id) {
        lastAiPost.value = updated
      }
      if (editingPost.value?.id === updated.id) {
        editingPost.value = updated
      }
    }

    async function handleCreatePostWithMedia(
      payload: PostCreatePayload,
      imageFiles: File[],
      audioFile: File | null,
      publishImmediately = false,
      existingPostId: string | null = null,
    ) {
      savingPost.value = true
      try {
        let post: PostItem
        if (existingPostId) {
          // Update the existing draft in place instead of creating a duplicate post
          post = await updatePost(existingPostId, {
            title: payload.title,
            content: payload.content,
            hashtags: payload.hashtags,
            status: payload.status,
          })
        } else {
          post = await createPost(payload)
        }

        if (imageFiles.length > 0) {
          post = await uploadPostImages(post.id, imageFiles)
        }
        if (audioFile) {
          post = await uploadPostAudio(post.id, audioFile)
        }

        if (existingPostId) {
          replacePostInState(post)
        } else {
          posts.value = [post, ...posts.value]
          saveCachedPosts(posts.value)
        }

        if (publishImmediately) {
          const res = await publishPost(post.id, 'channel')
          replacePostInState(res.post)
          message.success(formatPublishToast(res, 'channel'))
        } else {
          const attached: string[] = []
          if (imageFiles.length > 1) attached.push(`${imageFiles.length} photos`)
          else if (imageFiles.length === 1) attached.push('photo')
          if (audioFile) attached.push('music')
          const verb = existingPostId ? 'Draft updated' : 'Post created'
          message.success(attached.length ? `${verb} with ${attached.join(' + ')}` : verb)
        }

        createTabRef.value?.resetManualForm()
        musicTabRef.value?.resetForm()
        activeTab.value = 'posts'
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to save post')
      } finally {
        savingPost.value = false
      }
    }

    async function handleGenerateSong(query: string, instructions?: string) {
      aiLoading.value = true
      try {
        const created = await generateSongPost(query, instructions)
        posts.value = [created, ...posts.value]
        saveCachedPosts(posts.value)
        lastAiPost.value = created
        message.success('AI post generated')
        activeTab.value = 'ai'
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'AI generation failed')
      } finally {
        aiLoading.value = false
      }
    }

    async function handleGenerateImage(file: File, instructions?: string) {
      aiLoading.value = true
      try {
        const created = await generateImagePost(file, instructions)
        posts.value = [created, ...posts.value]
        saveCachedPosts(posts.value)
        lastAiPost.value = created
        message.success('AI post generated from image')
        activeTab.value = 'ai'
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Image AI generation failed')
      } finally {
        aiLoading.value = false
      }
    }

    function openEditModal(post: PostItem) {
      editingPost.value = post
      showEditModal.value = true
    }

    async function handleSaveEdit(postId: string, payload: PostUpdatePayload) {
      savingPost.value = true
      try {
        const updated = await updatePost(postId, payload)
        replacePostInState(updated)
        showEditModal.value = false
        message.success('Post updated')
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to update post')
      } finally {
        savingPost.value = false
      }
    }

    async function handleUploadPostImages(postId: string, files: File[]) {
      imageBusy.value = true
      try {
        const updated = await uploadPostImages(postId, files)
        replacePostInState(updated)
        message.success(
          files.length > 1
            ? `Attached ${files.length} photos`
            : `Attached photo "${files[0]?.name || 'photo'}"`,
        )
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to upload photos')
      } finally {
        imageBusy.value = false
      }
    }

    async function handleDeletePostImageById(postId: string, imageId: string) {
      imageBusy.value = true
      try {
        const updated = await deletePostImageById(postId, imageId)
        replacePostInState(updated)
        message.success('Photo removed')
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to remove photo')
      } finally {
        imageBusy.value = false
      }
    }

    async function handleDeleteAllPostImages(postId: string) {
      imageBusy.value = true
      try {
        const updated = await deletePostImage(postId)
        replacePostInState(updated)
        message.success('All photos removed')
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to remove photos')
      } finally {
        imageBusy.value = false
      }
    }

    async function handleUploadPostAudio(postId: string, file: File) {
      audioBusy.value = true
      try {
        const updated = await uploadPostAudio(postId, file)
        replacePostInState(updated)
        message.success(`Attached "${file.name}"`)
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to upload audio')
      } finally {
        audioBusy.value = false
      }
    }

    async function handleDeletePostAudio(postId: string) {
      audioBusy.value = true
      try {
        const updated = await deletePostAudio(postId)
        replacePostInState(updated)
        message.success('Audio removed')
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to remove audio')
      } finally {
        audioBusy.value = false
      }
    }

    async function handleApprove(postId: string) {
      busyPostId.value = postId
      try {
        const updated = await approvePost(postId)
        replacePostInState(updated)
        message.success('Post approved')
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to approve post')
      } finally {
        busyPostId.value = null
      }
    }

    async function handlePublish(postId: string, target: 'channel' | 'manager') {
      busyPostId.value = postId
      try {
        const res = await publishPost(postId, target)
        replacePostInState(res.post)
        message.success(formatPublishToast(res, target))
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to send to Telegram')
        void loadLogs()
      } finally {
        busyPostId.value = null
      }
    }

    async function handleDelete(postId: string) {
      busyPostId.value = postId
      try {
        await deletePost(postId)
        posts.value = posts.value.filter((p) => p.id !== postId)
        saveCachedPosts(posts.value)
        if (lastAiPost.value?.id === postId) {
          lastAiPost.value = null
        }
        message.success('Post deleted')
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to delete post')
      } finally {
        busyPostId.value = null
      }
    }

    function renderActiveView() {
      switch (activeTab.value) {
        case 'posts':
          return h(PostsListTab, {
            posts: posts.value,
            loading: loadingPosts.value,
            syncing: syncingTelegram.value,
            busyPostId: busyPostId.value,
            channelUsername: channelUsername.value,
            onRefresh: () => loadPosts(true),
            onSyncTelegram: () => handleSyncTelegram(false),
            onEdit: openEditModal,
            onApprove: handleApprove,
            onPublish: handlePublish,
            onDelete: handleDelete,
            onGoCreate: () => {
              activeTab.value = 'create'
            },
          })
        case 'create':
          return h(CreatePostTab, {
            ref: createTabRef,
            saving: savingPost.value,
            aiLoading: aiLoading.value,
            channelUsername: channelUsername.value,
            onCreate: (
              payload: PostCreatePayload,
              imageFiles: File[],
              audioFile: File | null,
            ) => handleCreatePostWithMedia(payload, imageFiles, audioFile, false, null),
            onCreateAndPublish: (
              payload: PostCreatePayload,
              imageFiles: File[],
              audioFile: File | null,
            ) => handleCreatePostWithMedia(payload, imageFiles, audioFile, true, null),
            onGenerateSong: handleGenerateSong,
            onGenerateImage: handleGenerateImage,
          })
        case 'ai':
          return h(AiStudioTab, {
            loading: aiLoading.value,
            lastGenerated: lastAiPost.value,
            busyPostId: busyPostId.value,
            channelUsername: channelUsername.value,
            onGenerateSong: handleGenerateSong,
            onGenerateImage: handleGenerateImage,
            onEdit: openEditModal,
            onApprove: handleApprove,
            onPublish: handlePublish,
            onDelete: handleDelete,
          })
        case 'music':
          return h(MusicPostTab, {
            ref: musicTabRef,
            saving: savingPost.value,
            posts: posts.value,
            channelUsername: channelUsername.value,
            onCreate: (
              payload: PostCreatePayload,
              imageFiles: File[],
              audioFile: File | null,
              existingPostId: string | null,
            ) => handleCreatePostWithMedia(payload, imageFiles, audioFile, false, existingPostId),
            onCreateAndPublish: (
              payload: PostCreatePayload,
              imageFiles: File[],
              audioFile: File | null,
              existingPostId: string | null,
            ) => handleCreatePostWithMedia(payload, imageFiles, audioFile, true, existingPostId),
          })
        case 'telegram':
          return h(TelegramBotTab, {
            telegramStatus: telegramStatus.value,
            loadingStatus: loadingTgStatus.value,
            syncing: syncingTelegram.value,
            posts: posts.value,
            busyPostId: busyPostId.value,
            onRefreshStatus: loadHealthAndTelegram,
            onSyncTelegram: () => handleSyncTelegram(false),
            onPublish: handlePublish,
            onEdit: openEditModal,
          })
        case 'logs':
          return h(LogsTab, {
            logs: logs.value,
            loading: loadingLogs.value,
            onRefresh: loadLogs,
            onClear: handleClearLogs,
          })
        case 'team':
          return currentUser.value
            ? h(TeamTab, {
                currentUser: currentUser.value,
                users: teamUsers.value,
                loading: loadingTeam.value,
                saving: savingTeam.value,
                onRefresh: loadTeam,
                onCreateUser: handleCreateTeamUser,
                onUpdateUser: handleUpdateTeamUser,
                onDeleteUser: handleDeleteTeamUser,
                onChangePassword: handleChangePassword,
              })
            : null
      }
    }

    onMounted(async () => {
      setUnauthorizedHandler(() => {
        if (currentUser.value) {
          resetSessionState()
          message.warning('Session expired — please sign in again')
        }
      })

      if (getAuthToken()) {
        try {
          currentUser.value = await fetchCurrentUser()
          apiOnline.value = true
          await hydrateAuthenticatedData()
        } catch {
          clearAuthToken()
          resetSessionState()
        }
      } else {
        void loadHealthAndTelegram()
      }
      authChecked.value = true

      // Auto-reconnect and reload posts if backend was restarting
      reconnectTimer = setInterval(async () => {
        if (currentUser.value && !apiOnline.value) {
          try {
            await fetchHealth()
            apiOnline.value = true
            await hydrateAuthenticatedData()
          } catch {
            // still restarting
          }
        }
      }, 3_000)

      // Periodically check if any published post was deleted from Telegram
      syncTimer = setInterval(() => {
        if (
          currentUser.value &&
          apiOnline.value &&
          posts.value.some((p) => p.status === 'published')
        ) {
          void handleSyncTelegram(true)
        }
      }, 30_000)
    })

    onBeforeUnmount(() => {
      setUnauthorizedHandler(null)
      if (reconnectTimer !== null) {
        clearInterval(reconnectTimer)
        reconnectTimer = null
      }
      if (syncTimer !== null) {
        clearInterval(syncTimer)
        syncTimer = null
      }
    })

    return () =>
      h(
        NConfigProvider,
        { theme: isDark.value ? darkTheme : null },
        {
          default: () => {
            if (!authChecked.value) {
              return h(
                NLayout,
                { class: 'min-h-screen flex items-center justify-center' },
                { default: () => h(NSpin, { size: 'large' }) },
              )
            }

            if (!currentUser.value) {
              return h(
                NLayout,
                { class: 'min-h-screen' },
                {
                  default: () =>
                    h(LoginView, {
                      loading: loginLoading.value,
                      error: loginError.value,
                      isDark: isDark.value,
                      onSubmit: handleLogin,
                      onToggleTheme: () => {
                        isDark.value = !isDark.value
                      },
                    }),
                },
              )
            }

            return h(
              NLayout,
              {
                hasSider: true,
                class: 'min-h-screen',
              },
              {
                default: () => [
                  h(
                    NLayoutSider,
                    {
                      bordered: true,
                      collapseMode: 'width',
                      collapsedWidth: 64,
                      width: 240,
                      showTrigger: true,
                      collapsed: collapsed.value,
                      'onUpdate:collapsed': (val: boolean) => {
                        collapsed.value = val
                      },
                    },
                    {
                      default: () =>
                        h('div', { class: 'flex flex-col justify-between h-full py-4' }, [
                          h('div', { class: 'space-y-4' }, [
                            h(
                              'div',
                              { class: 'px-4 flex items-center gap-2.5' },
                              [
                                h('div', { class: 'brand-badge' }, [
                                  h('i', { class: 'fa-solid fa-headphones' }),
                                ]),
                                !collapsed.value
                                  ? h('div', { class: 'min-w-0' }, [
                                      h(
                                        'div',
                                        { class: 'text-base font-bold truncate leading-snug' },
                                        'UA Music',
                                      ),
                                      h(
                                        'div',
                                        { class: 'text-[11px] opacity-65 truncate' },
                                        channelUsername.value,
                                      ),
                                    ])
                                  : null,
                              ],
                            ),
                            h(NMenu, {
                              collapsed: collapsed.value,
                              collapsedWidth: 64,
                              collapsedIconSize: 18,
                              value: activeTab.value,
                              options: menuOptions.value,
                              'onUpdate:value': (key: TabKey) => {
                                activeTab.value = key
                                if (key === 'logs') {
                                  void loadLogs()
                                } else if (key === 'team') {
                                  void loadTeam()
                                }
                              },
                            }),
                          ]),
                          !collapsed.value
                            ? h('div', { class: 'px-4 space-y-2' }, [
                                h(
                                  'div',
                                  {
                                    class:
                                      'rounded-md border border-neutral-700/40 px-2.5 py-2 space-y-1.5',
                                  },
                                  [
                                    h(
                                      'div',
                                      { class: 'flex items-center justify-between gap-1.5' },
                                      [
                                        h(
                                          'span',
                                          { class: 'text-xs font-medium truncate' },
                                          currentUser.value?.username,
                                        ),
                                        h(
                                          NTag,
                                          {
                                            size: 'tiny',
                                            type:
                                              currentUser.value?.role === 'admin'
                                                ? 'info'
                                                : 'default',
                                            class: 'uppercase shrink-0',
                                          },
                                          { default: () => currentUser.value?.role },
                                        ),
                                      ],
                                    ),
                                    h(
                                      NButton,
                                      {
                                        size: 'tiny',
                                        quaternary: true,
                                        type: 'error',
                                        block: true,
                                        onClick: handleLogout,
                                      },
                                      {
                                        icon: () =>
                                          h('i', { class: 'fa-solid fa-right-from-bracket' }),
                                        default: () => 'Sign Out',
                                      },
                                    ),
                                  ],
                                ),
                                h(
                                  NSpace,
                                  { size: 'small', wrap: true },
                                  {
                                    default: () => [
                                      h(
                                        NTag,
                                        {
                                          size: 'small',
                                          type: apiOnline.value ? 'success' : 'error',
                                        },
                                        {
                                          default: () =>
                                            apiOnline.value ? 'API Online' : 'API Offline',
                                        },
                                      ),
                                      h(
                                        NTag,
                                        {
                                          size: 'small',
                                          type: telegramStatus.value?.connected
                                            ? 'info'
                                            : 'warning',
                                        },
                                        {
                                          default: () =>
                                            telegramStatus.value?.connected
                                              ? telegramStatus.value.bot_username ||
                                                channelUsername.value
                                              : 'TG Offline',
                                        },
                                      ),
                                    ],
                                  },
                                ),
                                h(
                                  NButton,
                                  {
                                    size: 'small',
                                    secondary: true,
                                    block: true,
                                    onClick: () => {
                                      isDark.value = !isDark.value
                                    },
                                  },
                                  {
                                    icon: () =>
                                      h('i', {
                                        class: isDark.value
                                          ? 'fa-solid fa-sun'
                                          : 'fa-solid fa-moon',
                                      }),
                                    default: () => (isDark.value ? 'Light Mode' : 'Dark Mode'),
                                  },
                                ),
                              ])
                            : null,
                        ]),
                    },
                  ),
                  h(
                    NLayoutContent,
                    {
                      contentStyle: 'padding: 24px 28px;',
                    },
                    {
                      default: () => [
                        h('div', { class: 'max-w-6xl mx-auto' }, [
                          h('div', { class: 'page-header' }, [
                            h('div', { class: 'space-y-1 min-w-0' }, [
                              h(
                                'h1',
                                {
                                  class: 'text-xl font-bold tracking-tight',
                                  style: 'margin: 0;',
                                },
                                tabMeta.value[activeTab.value].title,
                              ),
                              h(
                                'p',
                                {
                                  class: 'text-xs opacity-70',
                                  style: 'margin: 0;',
                                },
                                tabMeta.value[activeTab.value].subtitle,
                              ),
                            ]),
                            h(
                              NSpace,
                              { size: 'small', align: 'center' },
                              {
                                default: () => [
                                  h(
                                    NTag,
                                    { size: 'small', bordered: false, type: 'info' },
                                    { default: () => channelUsername.value },
                                  ),
                                  h(
                                    NTag,
                                    {
                                      size: 'small',
                                      bordered: false,
                                      type: apiOnline.value ? 'success' : 'error',
                                    },
                                    {
                                      default: () =>
                                        apiOnline.value ? 'API Online' : 'API Offline',
                                    },
                                  ),
                                ],
                              },
                            ),
                          ]),
                          renderActiveView(),
                        ]),
                        h(EditPostModal, {
                          show: showEditModal.value,
                          post: editingPost.value,
                          saving: savingPost.value,
                          imageBusy: imageBusy.value,
                          audioBusy: audioBusy.value,
                          'onUpdate:show': (val: boolean) => {
                            showEditModal.value = val
                          },
                          onSave: handleSaveEdit,
                          onPublish: handlePublish,
                          onUploadImages: handleUploadPostImages,
                          onDeleteImageById: handleDeletePostImageById,
                          onDeleteAllImages: handleDeleteAllPostImages,
                          onUploadAudio: handleUploadPostAudio,
                          onDeleteAudio: handleDeletePostAudio,
                        }),
                      ],
                    },
                  ),
                ],
              },
            )
          },
        },
      )
  },
})
</script>

<template>
  <NMessageProvider>
    <DashboardShell />
  </NMessageProvider>
</template>
