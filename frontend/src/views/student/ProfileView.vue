<template>
  <div class="page-card">
    <div class="profile-head">
      <h2 class="page-title">个人资料</h2>
      <span class="save-status" :class="saveStatus">{{ saveStatusText }}</span>
    </div>
    <el-form label-width="110px" style="max-width: 640px" v-loading="loading">
      <el-form-item label="账号">
        <span>{{ form.username }}</span>
      </el-form-item>
      <el-form-item label="姓名">
        <el-input v-model="form.real_name" maxlength="64" @blur="autoSave" />
      </el-form-item>
      <el-form-item label="手机号">
        <el-input
          v-model="form.phone"
          maxlength="11"
          placeholder="请输入手机号"
          @blur="autoSave"
        />
      </el-form-item>
      <el-form-item label="目标岗位" required>
        <div class="pos-list">
          <div v-for="(p, idx) in form.target_positions" :key="idx" class="pos-row">
            <el-input
              v-model="form.target_positions[idx]"
              maxlength="64"
              placeholder="请输入目标岗位"
              @blur="autoSave"
            />
            <el-button
              v-if="form.target_positions.length > 1"
              link
              type="danger"
              @click="removePos(idx)"
            >
              删除
            </el-button>
          </div>
          <el-button
            v-if="form.target_positions.length < 3"
            link
            type="primary"
            @click="addPos"
          >
            + 添加岗位
          </el-button>
        </div>
      </el-form-item>
      <p class="auto-hint">修改姓名、手机号或岗位后，失焦即自动保存</p>
    </el-form>

    <InterviewAnalyticsPanel :loader="loadMyAnalytics" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import { useUserStore } from '@/stores/user'
import InterviewAnalyticsPanel from '@/components/InterviewAnalyticsPanel.vue'

const store = useUserStore()
const loading = ref(false)
const saving = ref(false)
const saveState = ref<'idle' | 'saving' | 'saved' | 'error'>('idle')
const form = reactive({
  username: '',
  real_name: '',
  phone: '',
  target_positions: [''] as string[],
})
const lastSaved = ref('')

const saveStatus = computed(() => saveState.value)
const saveStatusText = computed(() => {
  if (saveState.value === 'saving') return '保存中…'
  if (saveState.value === 'saved') return '已自动保存'
  if (saveState.value === 'error') return '保存失败'
  return ''
})

function loadMyAnalytics() {
  return api.myInterviewAnalytics({ limit: 10 })
}

function snapshotOf(data: {
  real_name: string
  phone: string
  target_positions: string[]
}) {
  return JSON.stringify({
    real_name: data.real_name.trim(),
    phone: data.phone.trim(),
    target_positions: data.target_positions.map((s) => s.trim()).filter(Boolean),
  })
}

function syncFormFromUser(data: any) {
  form.username = data.username
  form.real_name = data.real_name
  form.phone = data.phone || ''
  const list = [...(data.target_positions || [])]
  form.target_positions = list.length ? list : ['']
  lastSaved.value = snapshotOf(form)
}

function addPos() {
  if (form.target_positions.length >= 3) return
  form.target_positions.push('')
}

async function removePos(idx: number) {
  form.target_positions.splice(idx, 1)
  if (!form.target_positions.length) form.target_positions.push('')
  await autoSave()
}

async function load() {
  loading.value = true
  try {
    const data = await store.fetchMe()
    syncFormFromUser(data)
  } finally {
    loading.value = false
  }
}

async function autoSave() {
  if (loading.value || saving.value) return

  const real_name = form.real_name.trim()
  const phone = form.phone.trim()
  const positions = form.target_positions.map((s) => s.trim()).filter(Boolean)

  if (!real_name) {
    ElMessage.warning('请填写姓名')
    return
  }
  if (phone && !/^1\d{10}$/.test(phone)) {
    ElMessage.warning('手机号格式不正确')
    return
  }
  if (!positions.length) return
  if (positions.length > 3) {
    ElMessage.warning('目标岗位最多 3 个')
    return
  }

  const next = snapshotOf({ real_name, phone, target_positions: positions })
  if (next === lastSaved.value) return

  saving.value = true
  saveState.value = 'saving'
  try {
    await api.updateMe({ real_name, phone, target_positions: positions })
    const data = await store.fetchMe()
    syncFormFromUser(data)
    saveState.value = 'saved'
  } catch (e: any) {
    saveState.value = 'error'
    ElMessage.error(e.message || '保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.profile-head {
  display: flex;
  align-items: baseline;
  gap: 12px;
  margin-bottom: 4px;
}
.profile-head .page-title { margin-bottom: 0; }
.save-status {
  font-size: 13px;
  color: #9ca3af;
  min-height: 1.2em;
}
.save-status.saving { color: #2563eb; }
.save-status.saved { color: #059669; }
.save-status.error { color: #dc2626; }
.auto-hint {
  margin: 0 0 8px 110px;
  font-size: 12px;
  color: #9ca3af;
}
.pos-list { width: 100%; }
.pos-row { display: flex; gap: 8px; align-items: center; margin-bottom: 8px; }

@media (max-width: 900px) {
  .auto-hint { margin-left: 0; }
}
</style>
