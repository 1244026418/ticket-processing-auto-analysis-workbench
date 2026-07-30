<script setup>
import { Bot, ChevronRight, Inbox } from 'lucide-vue-next'

defineProps({
  tickets: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  emptyText: { type: String, default: '暂无符合条件的工单' },
})

const emit = defineEmits(['select'])

const priorityClass = {
  P0: 'bg-red-50 text-red-700 ring-red-600/10',
  P1: 'bg-amber-50 text-amber-700 ring-amber-600/10',
  P2: 'bg-blue-50 text-blue-700 ring-blue-600/10',
}

const statusMeta = {
  pending: { label: '待处理', class: 'bg-amber-50 text-amber-700 ring-amber-600/10' },
  processing: { label: '处理中', class: 'bg-blue-50 text-blue-700 ring-blue-600/10' },
  closed: { label: '已关闭', class: 'bg-emerald-50 text-emerald-700 ring-emerald-600/10' },
}

const analysisMeta = {
  generated: { label: '待复核', class: 'text-amber-700 bg-amber-50' },
  modified: { label: '已修改', class: 'text-violet-700 bg-violet-50' },
  confirmed: { label: '已确认', class: 'text-emerald-700 bg-emerald-50' },
}

function formatDate(value) {
  if (!value) return '-'
  return new Intl.DateTimeFormat('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(new Date(value))
}
</script>

<template>
  <div class="overflow-x-auto">
    <table class="w-full min-w-[1020px] table-fixed text-left">
      <thead>
        <tr class="border-b border-gray-200 bg-gray-50 text-xs font-semibold text-gray-500">
          <th class="w-36 px-5 py-3">工单 ID</th>
          <th class="w-[31%] px-4 py-3">标题</th>
          <th class="w-28 px-4 py-3">分类</th>
          <th class="w-20 px-4 py-3">优先级</th>
          <th class="w-24 px-4 py-3">状态</th>
          <th class="w-36 px-4 py-3">AI 分析</th>
          <th class="w-32 px-4 py-3">创建时间</th>
          <th class="w-24 px-4 py-3 text-right">操作</th>
        </tr>
      </thead>
      <tbody v-if="loading">
        <tr v-for="index in 6" :key="index" class="border-b border-gray-100">
          <td v-for="cell in 8" :key="cell" class="px-4 py-4">
            <div class="h-4 animate-pulse rounded bg-gray-100" :class="cell === 2 ? 'w-full' : 'w-16'" />
          </td>
        </tr>
      </tbody>
      <tbody v-else-if="tickets.length">
        <tr
          v-for="ticket in tickets"
          :key="ticket.id"
          class="cursor-pointer border-b border-gray-100 text-sm transition-colors last:border-0 hover:bg-gray-50"
          @click="emit('select', ticket)"
        >
          <td class="px-5 py-4 font-medium text-gray-600">{{ ticket.ticket_no }}</td>
          <td class="px-4 py-4">
            <p class="truncate font-medium text-gray-950" :title="ticket.title">{{ ticket.title }}</p>
            <p class="mt-1 truncate text-xs text-gray-500">{{ ticket.requester_name }}</p>
          </td>
          <td class="px-4 py-4 text-gray-600">{{ ticket.category }}</td>
          <td class="px-4 py-4">
            <span class="inline-flex rounded-md px-2 py-1 text-xs font-semibold ring-1 ring-inset" :class="priorityClass[ticket.priority]">
              {{ ticket.priority }}
            </span>
          </td>
          <td class="px-4 py-4">
            <span class="inline-flex rounded-md px-2 py-1 text-xs font-medium ring-1 ring-inset" :class="statusMeta[ticket.status].class">
              {{ statusMeta[ticket.status].label }}
            </span>
          </td>
          <td class="px-4 py-4">
            <span
              v-if="ticket.analysis_status"
              class="inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-2 py-1 text-xs font-medium"
              :class="analysisMeta[ticket.analysis_status].class"
            >
              <Bot :size="13" />
              {{ analysisMeta[ticket.analysis_status].label }}
              <span v-if="ticket.analysis_confidence" class="tabular-nums">{{ Math.round(ticket.analysis_confidence * 100) }}%</span>
            </span>
            <span v-else class="text-xs text-gray-400">未分析</span>
          </td>
          <td class="px-4 py-4 text-xs text-gray-500">{{ formatDate(ticket.created_at) }}</td>
          <td class="px-4 py-4 text-right">
            <button
              class="inline-flex cursor-pointer items-center gap-1 rounded-lg px-2 py-1.5 text-sm font-medium text-blue-600 hover:bg-blue-50"
              @click.stop="emit('select', ticket)"
            >
              详情
              <ChevronRight :size="16" />
            </button>
          </td>
        </tr>
      </tbody>
    </table>

    <div v-if="!loading && !tickets.length" class="flex min-h-72 flex-col items-center justify-center px-6 text-center">
      <span class="flex h-12 w-12 items-center justify-center rounded-lg bg-gray-100 text-gray-400">
        <Inbox :size="23" />
      </span>
      <p class="mt-4 text-sm font-medium text-gray-700">{{ emptyText }}</p>
      <p class="mt-1 text-xs text-gray-500">调整筛选条件后重试</p>
    </div>
  </div>
</template>
