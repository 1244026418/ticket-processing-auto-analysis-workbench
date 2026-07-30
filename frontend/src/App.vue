<script setup>
import {
  AlertCircle,
  Bell,
  Bot,
  CheckCircle2,
  ChevronDown,
  Cloud,
  Menu,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  SlidersHorizontal,
  Sparkles,
  X,
  Zap,
} from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'

import { api } from './api'
import AISettingsModal from './components/AISettingsModal.vue'
import CreateTicketModal from './components/CreateTicketModal.vue'
import EditAnalysisModal from './components/EditAnalysisModal.vue'
import Sidebar from './components/Sidebar.vue'
import StatsCards from './components/StatsCards.vue'
import TicketDetailDrawer from './components/TicketDetailDrawer.vue'
import TicketTable from './components/TicketTable.vue'

const activeView = ref('tickets')
const mobileNavOpen = ref(false)
const loading = ref(true)
const detailLoading = ref(false)
const actionPending = ref(false)
const analyzing = ref(false)
const tickets = ref([])
const stats = reactive({
  total: 0,
  pending: 0,
  high_priority: 0,
  analyzed: 0,
  awaiting_review: 0,
  automatable: 0,
  categories: [],
})
const filters = reactive({ search: '', priority: '', status: '', category: '' })
const aiTab = ref('review')
const selectedTicket = ref(null)
const drawerOpen = ref(false)
const createOpen = ref(false)
const createSaving = ref(false)
const editOpen = ref(false)
const aiSettingsOpen = ref(false)
const analysisMode = ref('deepseek')
const deepseekApiKey = ref('')
const verifiedApiKey = ref('')
const connectionStatus = ref('unconfigured')
const statusBeforeSettings = ref('unconfigured')
const connectionError = ref('')
const connectionTesting = ref(false)
const pendingAnalyze = ref(false)
const aiConfig = reactive({
  provider: 'deepseek',
  base_url: 'https://api.deepseek.com',
  model: 'deepseek-v4-flash',
  key_persistence: 'memory_only',
  fallback_mode: 'rules',
})
const errorMessage = ref('')
const toast = reactive({ visible: false, type: 'success', message: '' })
let toastTimer

const categories = computed(() => {
  return [...new Set(tickets.value.map((ticket) => ticket.category))].filter(Boolean).sort()
})

const filteredTickets = computed(() => {
  const keyword = filters.search.trim().toLowerCase()
  return tickets.value.filter((ticket) => {
    const matchesKeyword =
      !keyword ||
      ticket.title.toLowerCase().includes(keyword) ||
      ticket.ticket_no.toLowerCase().includes(keyword) ||
      ticket.description.toLowerCase().includes(keyword)
    return (
      matchesKeyword &&
      (!filters.priority || ticket.priority === filters.priority) &&
      (!filters.status || ticket.status === filters.status) &&
      (!filters.category || ticket.category === filters.category)
    )
  })
})

const visibleTickets = computed(() => {
  if (activeView.value === 'tickets') return filteredTickets.value
  return filteredTickets.value.filter((ticket) => {
    if (aiTab.value === 'review') return ['generated', 'modified'].includes(ticket.analysis_status)
    if (aiTab.value === 'automatable') return ticket.analysis_can_auto_handle
    if (aiTab.value === 'low-confidence') {
      return ticket.analysis_status && ticket.analysis_confidence < 0.7
    }
    return Boolean(ticket.analysis_status)
  })
})

const hasFilters = computed(() => Object.values(filters).some(Boolean))

const pageMeta = computed(() => {
  if (activeView.value === 'ai-center') {
    return { title: 'AI 分析中心', description: '复核分析结论与自动处理建议' }
  }
  return { title: '工单列表', description: '查看、分析并处理客户工单' }
})

function notify(message, type = 'success') {
  clearTimeout(toastTimer)
  Object.assign(toast, { visible: true, type, message })
  toastTimer = setTimeout(() => {
    toast.visible = false
  }, 3200)
}

function showError(error) {
  const message = error instanceof Error ? error.message : '操作失败，请稍后重试'
  notify(message, 'error')
}

async function loadOverview(silent = false) {
  if (!silent) loading.value = true
  errorMessage.value = ''
  try {
    const [ticketResponse, statsResponse] = await Promise.all([api.listTickets(), api.stats()])
    tickets.value = ticketResponse.items
    Object.assign(stats, statsResponse)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '加载工单失败'
  } finally {
    loading.value = false
  }
}

async function loadAIConfig() {
  try {
    Object.assign(aiConfig, await api.aiConfig())
  } catch {
    // The defaults match the backend and keep the main workbench usable.
  }
}

async function openTicket(ticket) {
  drawerOpen.value = true
  detailLoading.value = true
  selectedTicket.value = null
  try {
    selectedTicket.value = await api.ticket(ticket.id)
  } catch (error) {
    drawerOpen.value = false
    showError(error)
  } finally {
    detailLoading.value = false
  }
}

async function refreshSelectedTicket() {
  if (!selectedTicket.value) return
  selectedTicket.value = await api.ticket(selectedTicket.value.id)
}

async function createTicket(payload) {
  createSaving.value = true
  try {
    const created = await api.createTicket(payload)
    createOpen.value = false
    await loadOverview(true)
    notify('工单创建成功')
    await openTicket(created)
  } catch (error) {
    showError(error)
  } finally {
    createSaving.value = false
  }
}

async function analyzeSelected() {
  if (!selectedTicket.value || actionPending.value) return
  if (analysisMode.value === 'deepseek' && !deepseekApiKey.value) {
    pendingAnalyze.value = true
    verifiedApiKey.value = ''
    statusBeforeSettings.value = connectionStatus.value
    aiSettingsOpen.value = true
    notify('请先配置 DeepSeek API 密钥', 'error')
    return
  }
  analyzing.value = true
  actionPending.value = true
  try {
    await api.analyze(selectedTicket.value.id, {
      mode: analysisMode.value,
      apiKey: analysisMode.value === 'deepseek' ? deepseekApiKey.value : '',
    })
    await Promise.all([refreshSelectedTicket(), loadOverview(true)])
    if (analysisMode.value === 'deepseek') {
      connectionStatus.value = 'ready'
      connectionError.value = ''
    }
    notify(`${analysisMode.value === 'deepseek' ? 'DeepSeek' : '本地规则'} 分析已完成，请进行人工复核`)
  } catch (error) {
    if (analysisMode.value === 'deepseek') {
      connectionStatus.value = 'error'
      connectionError.value = error instanceof Error ? error.message : 'DeepSeek 连接失败'
    }
    showError(error)
  } finally {
    analyzing.value = false
    actionPending.value = false
  }
}

function openAISettings() {
  mobileNavOpen.value = false
  pendingAnalyze.value = false
  verifiedApiKey.value = ''
  statusBeforeSettings.value = connectionStatus.value
  connectionError.value = ''
  aiSettingsOpen.value = true
}

function closeAISettings() {
  aiSettingsOpen.value = false
  pendingAnalyze.value = false
  verifiedApiKey.value = ''
  connectionStatus.value = statusBeforeSettings.value
  connectionError.value = ''
}

async function verifyAIConnection(apiKey) {
  connectionTesting.value = true
  connectionError.value = ''
  connectionStatus.value = 'testing'
  try {
    const result = await api.verifyDeepSeek(apiKey)
    verifiedApiKey.value = apiKey
    connectionStatus.value = 'ready'
    aiConfig.model = result.model || aiConfig.model
    notify('DeepSeek 连接成功')
  } catch (error) {
    connectionStatus.value = 'error'
    connectionError.value = error instanceof Error ? error.message : 'DeepSeek 连接失败'
  } finally {
    connectionTesting.value = false
  }
}

async function saveAISettings(payload) {
  const nextMode = payload.mode
  const nextKey = payload.apiKey.trim()
  if (nextMode === 'deepseek') {
    const verified =
      verifiedApiKey.value === nextKey ||
      (deepseekApiKey.value === nextKey && statusBeforeSettings.value === 'ready')
    deepseekApiKey.value = nextKey
    connectionStatus.value = verified ? 'ready' : 'configured'
  } else {
    connectionStatus.value = 'local'
    connectionError.value = ''
  }
  analysisMode.value = nextMode
  verifiedApiKey.value = ''
  aiSettingsOpen.value = false
  notify(nextMode === 'deepseek' ? '已启用 DeepSeek v4 Flash' : '已切换到本地规则分析')
  if (pendingAnalyze.value) {
    pendingAnalyze.value = false
    await analyzeSelected()
  }
}

async function saveAnalysis(payload) {
  if (!selectedTicket.value || actionPending.value) return
  actionPending.value = true
  try {
    await api.editAnalysis(selectedTicket.value.id, payload)
    editOpen.value = false
    await Promise.all([refreshSelectedTicket(), loadOverview(true)])
    notify('人工修改已保存')
  } catch (error) {
    showError(error)
  } finally {
    actionPending.value = false
  }
}

async function confirmAnalysis() {
  if (!selectedTicket.value || actionPending.value) return
  actionPending.value = true
  try {
    selectedTicket.value = await api.confirmAnalysis(selectedTicket.value.id, { review_note: '' })
    await loadOverview(true)
    notify('AI 建议已确认并应用到工单')
  } catch (error) {
    showError(error)
  } finally {
    actionPending.value = false
  }
}

async function updateStatus(payload) {
  if (!selectedTicket.value || actionPending.value) return
  actionPending.value = true
  try {
    selectedTicket.value = await api.updateStatus(selectedTicket.value.id, payload)
    await loadOverview(true)
    notify('工单状态已更新')
  } catch (error) {
    showError(error)
  } finally {
    actionPending.value = false
  }
}

function clearFilters() {
  Object.assign(filters, { search: '', priority: '', status: '', category: '' })
}

function navigate(view) {
  activeView.value = view
  mobileNavOpen.value = false
  if (view === 'ai-center' && aiTab.value === 'review') {
    filters.status = ''
  }
}

function handleKeydown(event) {
  if (event.key !== 'Escape') return
  if (aiSettingsOpen.value) closeAISettings()
  else if (editOpen.value) editOpen.value = false
  else if (createOpen.value) createOpen.value = false
  else if (drawerOpen.value) drawerOpen.value = false
  else mobileNavOpen.value = false
}

watch([drawerOpen, createOpen, editOpen, aiSettingsOpen], ([drawer, create, edit, settings]) => {
  document.body.style.overflow = drawer || create || edit || settings ? 'hidden' : ''
})

onMounted(() => {
  loadOverview()
  loadAIConfig()
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
  document.body.style.overflow = ''
  clearTimeout(toastTimer)
})
</script>

<template>
  <div class="min-h-screen bg-gray-100">
    <Sidebar
      :active-view="activeView"
      :mobile-open="mobileNavOpen"
      :awaiting-review="stats.awaiting_review"
      :ai-status="connectionStatus"
      :analysis-mode="analysisMode"
      @navigate="navigate"
      @close="mobileNavOpen = false"
      @configure="openAISettings"
    />

    <div class="min-h-screen lg:pl-60">
      <header class="sticky top-0 z-30 flex h-16 items-center gap-4 border-b border-gray-200 bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-8">
        <button class="cursor-pointer rounded-lg p-2 text-gray-600 hover:bg-gray-100 lg:hidden" aria-label="打开导航" @click="mobileNavOpen = true">
          <Menu :size="20" />
        </button>
        <div class="relative max-w-xl flex-1">
          <Search class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" :size="18" />
          <input v-model="filters.search" class="form-input h-10 pl-10" placeholder="搜索标题、工单 ID 或问题描述" />
          <button
            v-if="filters.search"
            class="absolute right-2 top-1/2 -translate-y-1/2 cursor-pointer rounded p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-700"
            aria-label="清除搜索"
            @click="filters.search = ''"
          >
            <X :size="15" />
          </button>
        </div>
        <div class="ml-auto flex items-center gap-2">
          <button
            class="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-gray-200 bg-white px-2.5 text-sm font-medium text-gray-600 hover:bg-gray-50 sm:px-3"
            title="AI 接入设置"
            @click="openAISettings"
          >
            <Cloud :size="17" />
            <span class="hidden whitespace-nowrap xl:inline">
              {{ analysisMode === 'rules' ? '本地规则' : connectionStatus === 'ready' ? 'DeepSeek 已连接' : '配置 DeepSeek' }}
            </span>
            <span
              class="h-2 w-2 rounded-full"
              :class="analysisMode === 'rules' ? 'bg-gray-400' : connectionStatus === 'ready' ? 'bg-emerald-500' : connectionStatus === 'error' ? 'bg-red-500' : 'bg-amber-500'"
            />
          </button>
          <button class="relative cursor-pointer rounded-lg p-2 text-gray-500 hover:bg-gray-100" title="通知" aria-label="通知">
            <Bell :size="19" />
            <span v-if="stats.awaiting_review" class="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-red-500 ring-2 ring-white" />
          </button>
          <span class="ml-1 flex h-9 w-9 items-center justify-center rounded-full bg-gray-900 text-sm font-semibold text-white">客</span>
        </div>
      </header>

      <main class="mx-auto max-w-[1600px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 class="text-2xl font-semibold text-gray-950">{{ pageMeta.title }}</h1>
            <p class="mt-1 text-sm text-gray-500">{{ pageMeta.description }}</p>
          </div>
          <button v-if="activeView === 'tickets'" class="btn-primary" @click="createOpen = true">
            <Plus :size="18" />
            创建工单
          </button>
        </div>

        <div v-if="errorMessage" class="mt-6 flex items-center justify-between gap-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          <span class="flex items-center gap-2"><AlertCircle :size="17" />{{ errorMessage }}</span>
          <button class="cursor-pointer font-medium hover:underline" @click="loadOverview()">重新加载</button>
        </div>

        <template v-if="activeView === 'tickets'">
          <StatsCards class="mt-6" :stats="stats" :loading="loading" />
        </template>

        <template v-else>
          <section class="mt-6 grid grid-cols-3 overflow-hidden rounded-lg border border-gray-200 bg-white shadow-panel">
            <div class="flex min-h-24 items-center gap-3 border-r border-gray-200 px-5">
              <span class="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-50 text-amber-700"><ShieldAlert :size="20" /></span>
              <div><p class="text-2xl font-semibold text-gray-950">{{ stats.awaiting_review }}</p><p class="text-xs text-gray-500">等待复核</p></div>
            </div>
            <div class="flex min-h-24 items-center gap-3 border-r border-gray-200 px-5">
              <span class="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700"><Zap :size="20" /></span>
              <div><p class="text-2xl font-semibold text-gray-950">{{ stats.automatable }}</p><p class="text-xs text-gray-500">可自动处理</p></div>
            </div>
            <div class="flex min-h-24 items-center gap-3 px-5">
              <span class="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-700"><Bot :size="20" /></span>
              <div><p class="text-2xl font-semibold text-gray-950">{{ stats.analyzed }}</p><p class="text-xs text-gray-500">分析总数</p></div>
            </div>
          </section>

          <div class="mt-6 grid w-full grid-cols-2 rounded-lg border border-gray-300 bg-gray-50 p-1 sm:flex sm:w-fit">
            <button
              v-for="tab in [
                { id: 'review', label: '待复核' },
                { id: 'low-confidence', label: '低置信度' },
                { id: 'automatable', label: '可自动处理' },
                { id: 'all', label: '全部分析' },
              ]"
              :key="tab.id"
              class="h-9 cursor-pointer whitespace-nowrap rounded-md px-3 text-sm font-medium transition-colors sm:px-4"
              :class="aiTab === tab.id ? 'bg-white text-blue-700 shadow-sm' : 'text-gray-600 hover:text-gray-900'"
              @click="aiTab = tab.id"
            >
              {{ tab.label }}
            </button>
          </div>
        </template>

        <section class="panel mt-6 overflow-hidden">
          <div class="flex flex-wrap items-end gap-3 border-b border-gray-200 p-4">
            <div class="mr-1 flex items-center gap-2 self-center text-sm font-medium text-gray-700">
              <SlidersHorizontal :size="17" />
              筛选
            </div>
            <label class="block w-32">
              <span class="sr-only">优先级</span>
              <div class="relative">
                <select v-model="filters.priority" class="form-input cursor-pointer appearance-none pr-8">
                  <option value="">全部优先级</option>
                  <option value="P0">P0</option>
                  <option value="P1">P1</option>
                  <option value="P2">P2</option>
                </select>
                <ChevronDown class="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400" :size="15" />
              </div>
            </label>
            <label class="block w-32">
              <span class="sr-only">状态</span>
              <div class="relative">
                <select v-model="filters.status" class="form-input cursor-pointer appearance-none pr-8">
                  <option value="">全部状态</option>
                  <option value="pending">待处理</option>
                  <option value="processing">处理中</option>
                  <option value="closed">已关闭</option>
                </select>
                <ChevronDown class="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400" :size="15" />
              </div>
            </label>
            <label class="block w-36">
              <span class="sr-only">分类</span>
              <div class="relative">
                <select v-model="filters.category" class="form-input cursor-pointer appearance-none pr-8">
                  <option value="">全部分类</option>
                  <option v-for="category in categories" :key="category" :value="category">{{ category }}</option>
                </select>
                <ChevronDown class="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400" :size="15" />
              </div>
            </label>
            <button v-if="hasFilters" class="ml-auto inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium text-gray-500 hover:bg-gray-100 hover:text-gray-800" @click="clearFilters">
              <X :size="15" />
              清除筛选
            </button>
            <p v-else class="ml-auto text-xs text-gray-500">共 {{ visibleTickets.length }} 条</p>
          </div>

          <TicketTable
            :tickets="visibleTickets"
            :loading="loading"
            :empty-text="activeView === 'ai-center' ? '当前队列没有待处理项' : '暂无符合条件的工单'"
            @select="openTicket"
          />
        </section>
      </main>
    </div>

    <TicketDetailDrawer
      :open="drawerOpen"
      :ticket="selectedTicket"
      :loading="detailLoading"
      :analyzing="analyzing"
      :action-pending="actionPending"
      :analysis-mode="analysisMode"
      @close="drawerOpen = false"
      @analyze="analyzeSelected"
      @confirm="confirmAnalysis"
      @edit="editOpen = true"
      @status-change="updateStatus"
    />

    <CreateTicketModal :open="createOpen" :saving="createSaving" @close="createOpen = false" @submit="createTicket" />
    <EditAnalysisModal
      :open="editOpen"
      :analysis="selectedTicket?.analysis"
      :saving="actionPending"
      @close="editOpen = false"
      @submit="saveAnalysis"
    />
    <AISettingsModal
      :open="aiSettingsOpen"
      :mode="analysisMode"
      :api-key="deepseekApiKey"
      :verified-api-key="verifiedApiKey"
      :config="aiConfig"
      :connection-status="connectionStatus"
      :connection-error="connectionError"
      :testing="connectionTesting"
      @close="closeAISettings"
      @verify="verifyAIConnection"
      @save="saveAISettings"
    />

    <Transition name="fade">
      <div
        v-if="toast.visible"
        class="fixed bottom-6 right-6 z-[100] flex max-w-sm items-center gap-3 rounded-lg border bg-white px-4 py-3 text-sm font-medium shadow-lg"
        :class="toast.type === 'error' ? 'border-red-200 text-red-800' : 'border-emerald-200 text-gray-800'"
        role="status"
      >
        <AlertCircle v-if="toast.type === 'error'" :size="18" class="shrink-0 text-red-600" />
        <CheckCircle2 v-else :size="18" class="shrink-0 text-emerald-600" />
        {{ toast.message }}
      </div>
    </Transition>
  </div>
</template>
