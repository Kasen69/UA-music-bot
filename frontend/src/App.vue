<script setup lang="ts">
import { computed, defineComponent, h, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  NButton,
  NConfigProvider,
  NInput,
  NLayout,
  NLayoutContent,
  NLayoutSider,
  NMenu,
  NMessageProvider,
  NSpace,
  NTag,
  darkTheme,
  useMessage,
  type MenuOption,
} from 'naive-ui'
import {
  approvePost,
  clearLogs,
  createPost,
  deletePost,
  deletePostAudio,
  deletePostImage,
  fetchHealth,
  fetchLogs,
  fetchPosts,
  fetchTelegramStatus,
  generateImagePost,
  generateSongPost,
  getActorName,
  publishPost,
  setActorName,
  syncTelegramPosts,
  updatePost,
  uploadPostAudio,
  uploadPostImage,
} from './api/client'
import AiStudioTab from './components/AiStudioTab.vue'
import CreatePostTab from './components/CreatePostTab.vue'
import EditPostModal from './components/EditPostModal.vue'
import LogsTab from './components/LogsTab.vue'
import MusicPostTab from './components/MusicPostTab.vue'
import PostsListTab from './components/PostsListTab.vue'
import TelegramBotTab from './components/TelegramBotTab.vue'
import type {
  LogEntry,
  PostCreatePayload,
  PostItem,
  PostUpdatePayload,
  TelegramStatus,
} from './types/post'

type TabKey = 'posts' | 'create' | 'ai' | 'music' | 'telegram' | 'logs'

const DashboardShell = defineComponent({
  name: 'DashboardShell',
  setup() {
    const message = useMessage()
    const isDark = ref(true)
    const collapsed = ref(false)
    const activeTab = ref<TabKey>('posts')
    const actorName = ref(getActorName())

    const posts = ref<PostItem[]>([])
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

    const channelUsername = computed(
      () => telegramStatus.value?.channel_username || '@testautobotua',
    )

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
    ])

    function handleActorUpdate(val: string) {
      actorName.value = val
      setActorName(val)
    }

    async function loadHealthAndTelegram() {
      loadingTgStatus.value = true
      try {
        await fetchHealth()
        apiOnline.value = true
      } catch {
        apiOnline.value = false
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
      if (syncingTelegram.value) return
      syncingTelegram.value = true
      try {
        const res = await syncTelegramPosts()
        posts.value = res.posts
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
      loadingPosts.value = true
      try {
        posts.value = await fetchPosts()
        if (alsoSync && posts.value.some((p) => p.status === 'published')) {
          await handleSyncTelegram(true)
        }
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to load posts')
      } finally {
        loadingPosts.value = false
      }
    }

    function formatPublishToast(
      res: { chat_id: string; has_image?: boolean; has_audio?: boolean },
      target: 'channel' | 'manager',
    ): string {
      const parts: string[] = []
      if (res.has_image) parts.push('photo')
      if (res.has_audio) parts.push('music (next msg)')
      const suffix = parts.length ? ` with ${parts.join(' + ')}` : ''
      return target === 'channel'
        ? `Published${suffix} to ${res.chat_id}`
        : `Sent${suffix} to manager (${res.chat_id})`
    }

    async function handleCreatePostWithMedia(
      payload: PostCreatePayload,
      imageFile: File | null,
      audioFile: File | null,
      publishImmediately = false,
    ) {
      savingPost.value = true
      try {
        let post = await createPost(payload)
        if (imageFile) {
          post = await uploadPostImage(post.id, imageFile)
        }
        if (audioFile) {
          post = await uploadPostAudio(post.id, audioFile)
        }
        posts.value = [post, ...posts.value]

        if (publishImmediately) {
          const res = await publishPost(post.id, 'channel')
          replacePostInState(res.post)
          message.success(formatPublishToast(res, 'channel'))
        } else {
          const attached: string[] = []
          if (imageFile) attached.push('photo')
          if (audioFile) attached.push('music')
          message.success(
            attached.length ? `Post saved with ${attached.join(' + ')}` : 'Post created',
          )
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

    function replacePostInState(updated: PostItem) {
      posts.value = posts.value.map((p) => (p.id === updated.id ? updated : p))
      if (lastAiPost.value?.id === updated.id) {
        lastAiPost.value = updated
      }
      if (editingPost.value?.id === updated.id) {
        editingPost.value = updated
      }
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

    async function handleUploadPostImage(postId: string, file: File) {
      imageBusy.value = true
      try {
        const updated = await uploadPostImage(postId, file)
        replacePostInState(updated)
        message.success(`Attached photo "${file.name}"`)
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to upload photo')
      } finally {
        imageBusy.value = false
      }
    }

    async function handleDeletePostImage(postId: string) {
      imageBusy.value = true
      try {
        const updated = await deletePostImage(postId)
        replacePostInState(updated)
        message.success('Photo removed')
        void loadLogs()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to remove photo')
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
              imageFile: File | null,
              audioFile: File | null,
            ) => handleCreatePostWithMedia(payload, imageFile, audioFile, false),
            onCreateAndPublish: (
              payload: PostCreatePayload,
              imageFile: File | null,
              audioFile: File | null,
            ) => handleCreatePostWithMedia(payload, imageFile, audioFile, true),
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
              imageFile: File | null,
              audioFile: File | null,
            ) => handleCreatePostWithMedia(payload, imageFile, audioFile, false),
            onCreateAndPublish: (
              payload: PostCreatePayload,
              imageFile: File | null,
              audioFile: File | null,
            ) => handleCreatePostWithMedia(payload, imageFile, audioFile, true),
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
      }
    }

    onMounted(() => {
      loadHealthAndTelegram()
      loadPosts(true)
      loadLogs()

      // Periodically check if any published post was deleted from Telegram
      syncTimer = setInterval(() => {
        if (apiOnline.value && posts.value.some((p) => p.status === 'published')) {
          void handleSyncTelegram(true)
        }
      }, 30_000)
    })

    onBeforeUnmount(() => {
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
          default: () =>
            h(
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
                                h('i', { class: 'fa-solid fa-headphones text-lg shrink-0' }),
                                !collapsed.value
                                  ? h('span', { class: 'text-base font-bold truncate' }, 'UA Music')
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
                                }
                              },
                            }),
                          ]),
                          !collapsed.value
                            ? h('div', { class: 'px-4 space-y-2' }, [
                                h('div', { class: 'space-y-1' }, [
                                  h(
                                    'div',
                                    { class: 'text-[11px] uppercase tracking-wide opacity-60' },
                                    'Active User (Logs)',
                                  ),
                                  h(NInput, {
                                    size: 'tiny',
                                    value: actorName.value,
                                    placeholder: '@username or name',
                                    'onUpdate:value': handleActorUpdate,
                                  }),
                                ]),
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
                      contentStyle: 'padding: 24px;',
                    },
                    {
                      default: () => [
                        h('div', { class: 'max-w-6xl mx-auto' }, [renderActiveView()]),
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
                          onUploadImage: handleUploadPostImage,
                          onDeleteImage: handleDeletePostImage,
                          onUploadAudio: handleUploadPostAudio,
                          onDeleteAudio: handleDeletePostAudio,
                        }),
                      ],
                    },
                  ),
                ],
              },
            ),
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
