<script setup>
import {
  Bot,
  Check,
  CircleAlert,
  CircleCheck,
  CircleX,
  LoaderCircle,
  Pencil,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-vue-next'

defineProps({
  analysis: { type: Object, default: null },
  analyzing: { type: Boolean, default: false },
  actionPending: { type: Boolean, default: false },
  analysisMode: { type: String, default: 'deepseek' },
})

const emit = defineEmits(['analyze', 'confirm', 'edit'])

const priorityClass = {
  P0: 'bg-red-100 text-red-700',
  P1: 'bg-amber-100 text-amber-700',
  P2: 'bg-blue-100 text-blue-700',
}

const analysisStatus = {
  generated: { label: '等待人工复核', class: 'bg-amber-100 text-amber-800' },
  modified: { label: '人工已修改', class: 'bg-violet-100 text-violet-800' },
  confirmed: { label: '人工已确认', class: 'bg-emerald-100 text-emerald-800' },
}

const verificationIcon = {
  passed: CircleCheck,
  warning: CircleAlert,
  blocked: CircleX,
}

const verificationClass = {
  passed: 'text-emerald-600',
  warning: 'text-amber-600',
  blocked: 'text-red-600',
}
</script>

<template>
  <section class="border-l-4 border-blue-500 bg-blue-50 px-5 py-5">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div class="flex items-center gap-3">
        <span class="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white">
          <Bot :size="19" />
        </span>
        <div>
          <h3 class="text-sm font-semibold text-gray-950">AI 分析结果</h3>
          <p v-if="analysis" class="mt-0.5 text-xs text-gray-500">
            {{ analysis.provider === 'deepseek' ? analysis.model : '本地规则 v1' }} · 分析版本 v{{ analysis.version }}
          </p>
        </div>
      </div>
      <span
        v-if="analysis"
        class="rounded-md px-2.5 py-1 text-xs font-semibold"
        :class="analysisStatus[analysis.status].class"
      >
        {{ analysisStatus[analysis.status].label }}
      </span>
    </div>

    <div v-if="analyzing" class="flex min-h-56 flex-col items-center justify-center text-center">
      <LoaderCircle class="animate-spin text-blue-600" :size="28" />
      <p class="mt-4 text-sm font-medium text-gray-800">正在分析工单</p>
      <p class="mt-1 text-xs text-gray-500">
        {{ analysisMode === 'deepseek' ? 'DeepSeek 正在生成结构化结论' : '正在匹配本地分类规则' }}
      </p>
    </div>

    <div v-else-if="!analysis" class="flex min-h-56 flex-col items-center justify-center text-center">
      <span class="flex h-12 w-12 items-center justify-center rounded-lg bg-white text-blue-600 shadow-sm">
        <Sparkles :size="22" />
      </span>
      <p class="mt-4 text-sm font-medium text-gray-800">尚未生成分析结果</p>
      <button class="btn-primary mt-5" @click="emit('analyze')">
        <Sparkles :size="17" />
        {{ analysisMode === 'deepseek' ? '使用 DeepSeek 分析' : '使用本地规则分析' }}
      </button>
    </div>

    <div v-else class="mt-5 space-y-5">
      <div class="grid grid-cols-2 gap-x-5 gap-y-4 border-b border-blue-200 pb-5">
        <div>
          <p class="text-xs text-gray-500">工单分类</p>
          <p class="mt-1 text-sm font-semibold text-gray-900">{{ analysis.category }}</p>
        </div>
        <div>
          <p class="text-xs text-gray-500">建议优先级</p>
          <span class="mt-1 inline-flex rounded-md px-2 py-0.5 text-xs font-semibold" :class="priorityClass[analysis.priority]">
            {{ analysis.priority }}
          </span>
        </div>
        <div class="col-span-2">
          <div class="flex items-center justify-between gap-3">
            <p class="text-xs text-gray-500">判断把握度</p>
            <p class="text-sm font-semibold tabular-nums" :class="analysis.confidence < 0.7 ? 'text-red-700' : 'text-gray-900'">
              {{ Math.round(analysis.confidence * 100) }}%
            </p>
          </div>
          <div class="mt-2 h-2 overflow-hidden rounded-full bg-blue-100">
            <div
              class="h-full rounded-full transition-all duration-500"
              :class="analysis.confidence < 0.7 ? 'bg-red-500' : 'bg-blue-600'"
              :style="{ width: `${Math.round(analysis.confidence * 100)}%` }"
            />
          </div>
          <p v-if="analysis.confidence < 0.7" class="mt-2 flex items-center gap-1.5 text-xs font-medium text-red-700">
            <CircleAlert :size="14" />
            需人工复核
          </p>
        </div>
      </div>

      <div>
        <p class="text-xs font-semibold text-gray-700">内容摘要</p>
        <p class="mt-2 text-sm leading-6 text-gray-700">{{ analysis.summary }}</p>
      </div>

      <div>
        <p class="text-xs font-semibold text-gray-700">判断依据</p>
        <ul class="mt-2 space-y-2">
          <li v-for="item in analysis.evidence" :key="item" class="flex gap-2 text-sm leading-5 text-gray-700">
            <span class="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-500" />
            {{ item }}
          </li>
        </ul>
      </div>

      <div class="border-y border-blue-200 py-4">
        <div class="mb-3 flex items-center gap-2 text-xs font-semibold text-gray-700">
          <ShieldCheck :size="16" class="text-blue-600" />
          补充验证
        </div>
        <div class="space-y-3">
          <div v-for="check in analysis.verification" :key="check.name" class="flex items-start gap-2.5">
            <component :is="verificationIcon[check.status]" :size="17" class="mt-0.5 shrink-0" :class="verificationClass[check.status]" />
            <div>
              <p class="text-sm font-medium text-gray-800">{{ check.name }}</p>
              <p class="mt-0.5 text-xs leading-5 text-gray-600">{{ check.detail }}</p>
            </div>
          </div>
        </div>
      </div>

      <div class="flex items-start gap-3">
        <Users :size="18" class="mt-0.5 shrink-0 text-blue-600" />
        <div>
          <p class="text-xs text-gray-500">建议处理人</p>
          <p class="mt-1 text-sm font-medium text-gray-900">{{ analysis.suggested_team }} · {{ analysis.suggested_role }}</p>
        </div>
      </div>

      <div class="rounded-lg border p-4" :class="analysis.can_auto_handle ? 'border-emerald-200 bg-emerald-50' : 'border-amber-200 bg-amber-50'">
        <div class="flex items-center gap-2">
          <CircleCheck v-if="analysis.can_auto_handle" :size="18" class="text-emerald-600" />
          <CircleAlert v-else :size="18" class="text-amber-600" />
          <p class="text-sm font-semibold" :class="analysis.can_auto_handle ? 'text-emerald-800' : 'text-amber-800'">
            {{ analysis.can_auto_handle ? '适合自动处理' : '建议人工接管' }}
          </p>
        </div>
        <p class="mt-2 text-sm leading-6" :class="analysis.can_auto_handle ? 'text-emerald-800' : 'text-amber-800'">
          {{ analysis.action_suggestion }}
        </p>
        <div v-if="analysis.missing_information.length" class="mt-3 flex flex-wrap gap-2">
          <span
            v-for="item in analysis.missing_information"
            :key="item"
            class="rounded-md border border-amber-200 bg-white px-2 py-1 text-xs font-medium text-amber-800"
          >
            待补：{{ item }}
          </span>
        </div>
      </div>

      <div class="flex flex-wrap gap-2 pt-1">
        <button class="btn-secondary" :disabled="actionPending" @click="emit('analyze')">
          <RefreshCw :size="16" :class="actionPending ? 'animate-spin' : ''" />
          重新分析
        </button>
        <button class="btn-secondary" :disabled="actionPending" @click="emit('edit')">
          <Pencil :size="16" />
          修改建议
        </button>
        <button
          class="btn-primary ml-auto"
          :disabled="actionPending || analysis.status === 'confirmed'"
          @click="emit('confirm')"
        >
          <Check :size="17" />
          {{ analysis.status === 'confirmed' ? '已确认应用' : '确认 AI 建议' }}
        </button>
      </div>
    </div>
  </section>
</template>
