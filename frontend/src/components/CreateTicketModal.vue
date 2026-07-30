<script setup>
import { LoaderCircle, Plus, X } from 'lucide-vue-next'
import { reactive, watch } from 'vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  saving: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'submit'])

const form = reactive({
  title: '',
  description: '',
  requester_name: '',
  contact: '',
  channel: 'web',
})

watch(
  () => props.open,
  (open) => {
    if (open) {
      Object.assign(form, {
        title: '',
        description: '',
        requester_name: '',
        contact: '',
        channel: 'web',
      })
    }
  },
)

function submit() {
  if (!form.title.trim() || !form.description.trim() || props.saving) return
  emit('submit', {
    ...form,
    requester_name: form.requester_name.trim() || '匿名用户',
  })
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="open" class="fixed inset-0 z-[70] flex items-center justify-center bg-gray-950/40 p-4" @mousedown.self="emit('close')">
        <form class="panel max-h-[92vh] w-full max-w-xl overflow-y-auto p-6" @submit.prevent="submit">
          <div class="flex items-start justify-between gap-4">
            <div>
              <h2 class="text-lg font-semibold text-gray-950">创建工单</h2>
              <p class="mt-1 text-sm text-gray-500">记录用户问题并进入待处理队列</p>
            </div>
            <button type="button" class="cursor-pointer rounded-lg p-2 text-gray-500 hover:bg-gray-100" aria-label="关闭" @click="emit('close')">
              <X :size="19" />
            </button>
          </div>

          <div class="mt-6 space-y-5">
            <label class="block">
              <span class="mb-2 block text-sm font-medium text-gray-700">工单标题 <span class="text-red-500">*</span></span>
              <input v-model="form.title" class="form-input" minlength="4" maxlength="120" required placeholder="简要描述用户问题" />
            </label>

            <label class="block">
              <span class="mb-2 block text-sm font-medium text-gray-700">详细描述 <span class="text-red-500">*</span></span>
              <textarea
                v-model="form.description"
                class="form-input min-h-32 resize-y"
                minlength="8"
                maxlength="5000"
                required
                placeholder="建议包含订单号、金额、报错信息、用户诉求等"
              />
              <span class="mt-1 block text-right text-xs tabular-nums text-gray-400">{{ form.description.length }}/5000</span>
            </label>

            <div class="grid grid-cols-2 gap-4">
              <label class="block">
                <span class="mb-2 block text-sm font-medium text-gray-700">用户姓名</span>
                <input v-model="form.requester_name" class="form-input" maxlength="50" placeholder="匿名用户" />
              </label>
              <label class="block">
                <span class="mb-2 block text-sm font-medium text-gray-700">来源渠道</span>
                <select v-model="form.channel" class="form-input cursor-pointer">
                  <option value="web">网页</option>
                  <option value="app">App</option>
                  <option value="email">邮件</option>
                  <option value="phone">电话</option>
                </select>
              </label>
            </div>

            <label class="block">
              <span class="mb-2 block text-sm font-medium text-gray-700">联系方式</span>
              <input v-model="form.contact" class="form-input" maxlength="120" placeholder="手机号或邮箱（选填）" />
            </label>
          </div>

          <div class="mt-7 flex justify-end gap-3 border-t border-gray-200 pt-5">
            <button type="button" class="btn-secondary" :disabled="saving" @click="emit('close')">取消</button>
            <button type="submit" class="btn-primary" :disabled="saving || form.title.trim().length < 4 || form.description.trim().length < 8">
              <LoaderCircle v-if="saving" :size="17" class="animate-spin" />
              <Plus v-else :size="17" />
              {{ saving ? '正在创建' : '创建工单' }}
            </button>
          </div>
        </form>
      </div>
    </Transition>
  </Teleport>
</template>

