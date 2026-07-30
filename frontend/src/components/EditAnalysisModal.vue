<script setup>
import { LoaderCircle, Save, X } from 'lucide-vue-next'
import { reactive, watch } from 'vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  analysis: { type: Object, default: null },
  saving: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'submit'])

const form = reactive({
  category: '',
  priority: 'P2',
  summary: '',
  suggested_role: '',
  suggested_team: '',
  can_auto_handle: false,
  action_suggestion: '',
  missing_information_text: '',
  review_note: '',
})

watch(
  () => [props.open, props.analysis],
  () => {
    if (props.open && props.analysis) {
      Object.assign(form, {
        category: props.analysis.category,
        priority: props.analysis.priority,
        summary: props.analysis.summary,
        suggested_role: props.analysis.suggested_role,
        suggested_team: props.analysis.suggested_team,
        can_auto_handle: props.analysis.can_auto_handle,
        action_suggestion: props.analysis.action_suggestion,
        missing_information_text: props.analysis.missing_information.join('、'),
        review_note: '',
      })
    }
  },
  { deep: true },
)

function submit() {
  if (props.saving) return
  emit('submit', {
    category: form.category,
    priority: form.priority,
    summary: form.summary,
    suggested_role: form.suggested_role,
    suggested_team: form.suggested_team,
    can_auto_handle: form.can_auto_handle,
    action_suggestion: form.action_suggestion,
    missing_information: form.missing_information_text
      .split(/[、,，\n]/)
      .map((item) => item.trim())
      .filter(Boolean),
    review_note: form.review_note,
  })
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="open && analysis" class="fixed inset-0 z-[80] flex items-center justify-center bg-gray-950/45 p-4" @mousedown.self="emit('close')">
        <form class="panel max-h-[92vh] w-full max-w-2xl overflow-y-auto p-6" @submit.prevent="submit">
          <div class="flex items-start justify-between gap-4">
            <div>
              <h2 class="text-lg font-semibold text-gray-950">修改 AI 建议</h2>
              <p class="mt-1 text-sm text-gray-500">修改后将记录人工复核版本</p>
            </div>
            <button type="button" class="cursor-pointer rounded-lg p-2 text-gray-500 hover:bg-gray-100" aria-label="关闭" @click="emit('close')">
              <X :size="19" />
            </button>
          </div>

          <div class="mt-6 grid grid-cols-2 gap-5">
            <label class="block">
              <span class="mb-2 block text-sm font-medium text-gray-700">工单分类</span>
              <input v-model="form.category" class="form-input" required />
            </label>
            <div>
              <span class="mb-2 block text-sm font-medium text-gray-700">优先级</span>
              <div class="grid grid-cols-3 rounded-lg border border-gray-300 bg-gray-50 p-1">
                <button
                  v-for="priority in ['P0', 'P1', 'P2']"
                  :key="priority"
                  type="button"
                  class="h-8 cursor-pointer rounded-md text-sm font-semibold transition-colors"
                  :class="form.priority === priority ? 'bg-white text-blue-700 shadow-sm' : 'text-gray-500 hover:text-gray-800'"
                  @click="form.priority = priority"
                >
                  {{ priority }}
                </button>
              </div>
            </div>

            <label class="col-span-2 block">
              <span class="mb-2 block text-sm font-medium text-gray-700">摘要</span>
              <textarea v-model="form.summary" class="form-input min-h-24 resize-y" required />
            </label>

            <label class="block">
              <span class="mb-2 block text-sm font-medium text-gray-700">建议团队</span>
              <input v-model="form.suggested_team" class="form-input" required />
            </label>
            <label class="block">
              <span class="mb-2 block text-sm font-medium text-gray-700">建议角色</span>
              <input v-model="form.suggested_role" class="form-input" required />
            </label>

            <div class="col-span-2 flex items-center justify-between rounded-lg border border-gray-200 px-4 py-3">
              <div>
                <p class="text-sm font-medium text-gray-800">适合自动处理</p>
                <p class="mt-0.5 text-xs text-gray-500">仅调整建议，不执行真实自动操作</p>
              </div>
              <button
                type="button"
                role="switch"
                :aria-checked="form.can_auto_handle"
                class="relative h-6 w-11 cursor-pointer rounded-full transition-colors"
                :class="form.can_auto_handle ? 'bg-blue-600' : 'bg-gray-300'"
                @click="form.can_auto_handle = !form.can_auto_handle"
              >
                <span
                  class="absolute top-0.5 h-5 w-5 rounded-full bg-white shadow-sm transition-transform"
                  :class="form.can_auto_handle ? 'translate-x-5' : 'translate-x-0.5'"
                />
              </button>
            </div>

            <label class="col-span-2 block">
              <span class="mb-2 block text-sm font-medium text-gray-700">处理建议</span>
              <textarea v-model="form.action_suggestion" class="form-input min-h-24 resize-y" required />
            </label>

            <label class="col-span-2 block">
              <span class="mb-2 block text-sm font-medium text-gray-700">待补充信息</span>
              <input v-model="form.missing_information_text" class="form-input" placeholder="使用逗号分隔；无缺失信息时留空" />
            </label>

            <label class="col-span-2 block">
              <span class="mb-2 block text-sm font-medium text-gray-700">复核备注</span>
              <input v-model="form.review_note" class="form-input" maxlength="300" placeholder="记录修改原因（选填）" />
            </label>
          </div>

          <div class="mt-7 flex justify-end gap-3 border-t border-gray-200 pt-5">
            <button type="button" class="btn-secondary" :disabled="saving" @click="emit('close')">取消</button>
            <button type="submit" class="btn-primary" :disabled="saving">
              <LoaderCircle v-if="saving" :size="17" class="animate-spin" />
              <Save v-else :size="17" />
              {{ saving ? '正在保存' : '保存修改' }}
            </button>
          </div>
        </form>
      </div>
    </Transition>
  </Teleport>
</template>

