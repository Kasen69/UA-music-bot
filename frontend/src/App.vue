<script setup lang="ts">
import { computed, defineComponent, h, onMounted, ref } from 'vue'
import {
  NButton,
  NConfigProvider,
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
  createPost,
  deletePost,
  fetchHealth,
  fetchPosts,
  fetchTelegramStatus,
  generateImagePost,
  generateSongPost,
  publishPost,
  updatePost,
} from './api/client'
import AiStudioTab from './components/AiStudioTab.vue'
import CreatePostTab from './components/CreatePostTab.vue'
import EditPostModal from './components/EditPostModal.vue'
import MusicPostTab from './components/MusicPostTab.vue'
import PostsListTab from './components/PostsListTab.vue'
import TelegramBotTab from './components/TelegramBotTab.vue'
import type {
  PostCreatePayload,
  PostItem,
  PostUpdatePayload,
  TelegramStatus,
} from './types/post'

type TabKey = 'posts' | 'create' | 'ai' | 'music' | 'telegram'

const DashboardShell = defineComponent({
  name: 'DashboardShell',
  setup() {
    const message = useMessage()
    const isDark = ref(true)
    const collapsed = ref(false)
    const activeTab = ref<TabKey>('posts')

    const posts = ref<PostItem[]>([])
    const loadingPosts = ref(false)
    const savingPost = ref(false)
    const aiLoading = ref(false)
    const busyPostId = ref<string | null>(null)
    const lastAiPost = ref<PostItem | null>(null)

    const apiOnline = ref(false)
    const telegramStatus = ref<TelegramStatus | null>(null)
    const loadingTgStatus = ref(false)

    const editingPost = ref<PostItem | null>(null)
    const showEditModal = ref(false)
    const createTabRef = ref<InstanceType<typeof CreatePostTab> | null>(null)
    const musicTabRef = ref<InstanceType<typeof MusicPostTab> | null>(null)

    const channelUsername = computed(
      () => telegramStatus.value?.channel_username || '@uaoldmusic',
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
    ])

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

    async function loadPosts() {
      loadingPosts.value = true
      try {
        posts.value = await fetchPosts()
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to load posts')
      } finally {
        loadingPosts.value = false
      }
    }

    async function handleCreateManual(payload: PostCreatePayload) {
      savingPost.value = true
      try {
        const created = await createPost(payload)
        posts.value = [created, ...posts.value]
        createTabRef.value?.resetManualForm()
        musicTabRef.value?.resetForm()
        message.success('Post created')
        activeTab.value = 'posts'
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to create post')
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
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to update post')
      } finally {
        savingPost.value = false
      }
    }

    async function handleApprove(postId: string) {
      busyPostId.value = postId
      try {
        const updated = await approvePost(postId)
        replacePostInState(updated)
        message.success('Post approved')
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
        message.success(
          target === 'channel'
            ? `Published to ${res.chat_id}`
            : `Sent to manager (${res.chat_id})`,
        )
      } catch (err) {
        message.error(err instanceof Error ? err.message : 'Failed to send to Telegram')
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
            busyPostId: busyPostId.value,
            channelUsername: channelUsername.value,
            onRefresh: loadPosts,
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
            onCreate: handleCreateManual,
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
            onCreate: handleCreateManual,
          })
        case 'telegram':
          return h(TelegramBotTab, {
            telegramStatus: telegramStatus.value,
            loadingStatus: loadingTgStatus.value,
            posts: posts.value,
            busyPostId: busyPostId.value,
            onRefreshStatus: loadHealthAndTelegram,
            onPublish: handlePublish,
            onEdit: openEditModal,
          })
      }
    }

    onMounted(() => {
      loadHealthAndTelegram()
      loadPosts()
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
                              },
                            }),
                          ]),
                          !collapsed.value
                            ? h('div', { class: 'px-4 space-y-2' }, [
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
                          'onUpdate:show': (val: boolean) => {
                            showEditModal.value = val
                          },
                          onSave: handleSaveEdit,
                          onPublish: handlePublish,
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
