<script setup>
import {
  Bot,
  CheckCircle2,
  Clock3,
  FileText,
  LoaderCircle,
  Mail,
  Paperclip,
  Phone,
  Save,
  User,
  X,
} from 'lucide-vue-next'
import { ref, watch } from 'vue'

import AIAnalysisPanel from './AIAnalysisPanel.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  ticket: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  analyzing: { type: Boolean, default: false },
  actionPending: { type: Boolean, default: false },
  analysisMode: { type: String, default: 'deepseek' },
})

const emit = defineEmits(['close', 'analyze', 'confirm', 'edit', 'status-change'])

const selectedStatus = ref('pending')
const statusNote = ref('')

watch(
  () => props.ticket,
  (ticket) => {
    if (ticket) {
      selectedStatus.value = ticket.status
      statusNote.value = ''
    }
  },
  { immediate: true },
)

const statusMeta = {
  pending: { label: '待处理', class: 'bg-amber-50 text-amber-700 border-amber-200' },
  processing: { label: '处理中', class: 'bg-blue-50 text-blue-700 border-blue-200' },
  closed: { label: '已关闭', class: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
}

const channelMeta = {
  web: '网页',
  app: 'App',
  email: '邮件',
  phone: '电话',
}

const eventIcons = {
  created: FileText,
  analysis_generated: Bot,
  analysis_modified: Bot,
  analysis_confirmed: CheckCircle2,
  status_changed: Clock3,
}

function formatDate(value) {
  if (!value) return '-'
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(new Date(value))
}

function submitStatus() {
  if (!props.ticket || selectedStatus.value === props.ticket.status || props.actionPending) return
  emit('status-change', { status: selectedStatus.value, note: statusNote.value })
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <button
        v-if="open"
        class="fixed inset-0 z-[55] cursor-pointer bg-gray-950/30"
        aria-label="关闭工单详情"
        @click="emit('close')"
      />
    </Transition>
    <Transition name="drawer">
      <aside
        v-if="open"
        class="fixed inset-y-0 right-0 z-[60] flex w-full max-w-[760px] flex-col bg-white shadow-drawer"
        aria-label="工单详情"
      >
        <header class="flex min-h-16 shrink-0 items-center justify-between border-b border-gray-200 px-5 sm:px-7">
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <h2 class="truncate text-base font-semibold text-gray-950">工单详情</h2>
              <span v-if="ticket" class="text-xs font-medium text-gray-500">{{ ticket.ticket_no }}</span>
            </div>
          </div>
          <button class="cursor-pointer rounded-lg p-2 text-gray-500 hover:bg-gray-100 hover:text-gray-800" aria-label="关闭" @click="emit('close')">
            <X :size="20" />
          </button>
        </header>

        <div v-if="loading || !ticket" class="flex-1 space-y-5 overflow-hidden p-7">
          <div class="h-8 w-3/4 animate-pulse rounded bg-gray-100" />
          <div class="h-20 animate-pulse rounded-lg bg-gray-100" />
          <div class="h-80 animate-pulse rounded-lg bg-blue-50" />
        </div>

        <div v-else class="flex-1 overflow-y-auto">
          <div class="space-y-7 px-5 py-6 sm:px-7">
            <section>
              <div class="flex flex-wrap items-start justify-between gap-3">
                <h1 class="max-w-xl text-xl font-semibold leading-8 text-gray-950">{{ ticket.title }}</h1>
                <span class="rounded-md border px-2.5 py-1 text-xs font-semibold" :class="statusMeta[ticket.status].class">
                  {{ statusMeta[ticket.status].label }}
                </span>
              </div>
              <div class="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-gray-500">
                <span class="flex items-center gap-1.5"><User :size="14" />{{ ticket.requester_name }}</span>
                <span class="flex items-center gap-1.5">
                  <Mail v-if="ticket.channel === 'email'" :size="14" />
                  <Phone v-else-if="ticket.channel === 'phone'" :size="14" />
                  <FileText v-else :size="14" />
                  {{ channelMeta[ticket.channel] }}
                </span>
                <span class="flex items-center gap-1.5"><Clock3 :size="14" />{{ formatDate(ticket.created_at) }}</span>
              </div>
              <div class="mt-5 border-t border-gray-200 pt-5">
                <p class="text-xs font-semibold text-gray-500">问题描述</p>
                <p class="mt-2 whitespace-pre-wrap text-sm leading-7 text-gray-700">{{ ticket.description }}</p>
              </div>
              <div class="mt-5 flex items-center gap-3 rounded-lg border border-dashed border-gray-300 px-4 py-3 text-gray-500">
                <Paperclip :size="18" />
                <div>
                  <p class="text-sm font-medium text-gray-700">附件</p>
                  <p class="text-xs">暂无附件</p>
                </div>
              </div>
            </section>

            <AIAnalysisPanel
              :analysis="ticket.analysis"
              :analyzing="analyzing"
              :action-pending="actionPending"
              :analysis-mode="analysisMode"
              @analyze="emit('analyze')"
              @confirm="emit('confirm')"
              @edit="emit('edit')"
            />

            <section>
              <h3 class="text-sm font-semibold text-gray-900">处理记录</h3>
              <div class="mt-4 space-y-0">
                <div v-for="(event, index) in ticket.events" :key="event.id" class="relative flex gap-3 pb-5">
                  <div v-if="index < ticket.events.length - 1" class="absolute left-[15px] top-8 h-[calc(100%-24px)] w-px bg-gray-200" />
                  <span class="relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-gray-200 bg-white text-gray-500">
                    <component :is="eventIcons[event.event_type] || Clock3" :size="15" />
                  </span>
                  <div class="min-w-0 pt-0.5">
                    <p class="text-sm font-medium text-gray-800">{{ event.title }}</p>
                    <p v-if="event.detail" class="mt-1 text-xs leading-5 text-gray-600">{{ event.detail }}</p>
                    <p class="mt-1 text-xs text-gray-400">{{ event.actor }} · {{ formatDate(event.created_at) }}</p>
                  </div>
                </div>
              </div>
            </section>
          </div>
        </div>

        <footer v-if="ticket && !loading" class="shrink-0 border-t border-gray-200 bg-gray-50 px-5 py-4 sm:px-7">
          <div class="flex flex-col gap-3 sm:flex-row sm:items-end">
            <label class="block sm:w-44">
              <span class="mb-1.5 block text-xs font-medium text-gray-600">更新工单状态</span>
              <select v-model="selectedStatus" class="form-input cursor-pointer">
                <option value="pending">待处理</option>
                <option value="processing">处理中</option>
                <option value="closed">已关闭</option>
              </select>
            </label>
            <label class="block min-w-0 flex-1">
              <span class="mb-1.5 block text-xs font-medium text-gray-600">处理备注</span>
              <input v-model="statusNote" class="form-input" maxlength="300" placeholder="选填" />
            </label>
            <button class="btn-secondary shrink-0" :disabled="selectedStatus === ticket.status || actionPending" @click="submitStatus">
              <LoaderCircle v-if="actionPending" :size="16" class="animate-spin" />
              <Save v-else :size="16" />
              更新状态
            </button>
          </div>
        </footer>
      </aside>
    </Transition>
  </Teleport>
</template>
