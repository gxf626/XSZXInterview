<template>
  <div class="page-card">
    <div class="head">
      <h2 class="page-title">历史记录</h2>
      <el-button link type="primary" :loading="loading" @click="load(true)">刷新</el-button>
    </div>
    <el-table :data="items" stripe v-loading="loading && !items.length">
      <el-table-column label="序号" width="70">
        <template #default="{ $index }">{{ items.length - $index }}</template>
      </el-table-column>
      <el-table-column prop="position" label="岗位" />
      <el-table-column label="模式" width="90">
        <template #default="{ row }">{{ examModeText(row.exam_mode) }}</template>
      </el-table-column>
      <el-table-column label="类型" width="100">
        <template #default="{ row }">{{ interviewTypeText(row.interview_type) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="120">
        <template #default="{ row }">{{ sessionStatusText(row.status) }}</template>
      </el-table-column>
      <el-table-column prop="total_score" label="总分" width="90" />
      <el-table-column prop="created_at" label="创建时间" width="180" />
      <el-table-column label="操作" width="180">
        <template #default="{ row }">
          <el-button
            v-if="canEnter(row)"
            link
            type="primary"
            @click="enterSession(row)"
          >
            {{ actionText(row) }}
          </el-button>
          <span v-else-if="row.exam_mode === 'exam' && row.status === 'in_progress'" class="hint">
            考核中途退出不可续答
          </span>
          <el-button
            v-else
            link
            type="primary"
            @click="$router.push(`/student/interview/${row.id}/report`)"
          >
            查看报告
          </el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import { examModeText, interviewTypeText, sessionStatusText } from '@/utils/status'

const router = useRouter()
const items = ref<any[]>([])
const loading = ref(false)
let pollTimer: number | undefined

const PENDING = new Set(['generating', 'ready', 'in_progress', 'scoring'])

const needsPoll = computed(() =>
  items.value.some(
    (row) =>
      PENDING.has(row.status) ||
      row.report_status === 'scoring' ||
      row.report_status === 'failed',
  ),
)

function canEnter(row: any) {
  if (typeof row.can_continue === 'boolean') return row.can_continue
  return (
    row.status === 'generating' ||
    row.status === 'ready' ||
    (row.status === 'in_progress' && row.exam_mode === 'practice')
  )
}

function actionText(row: any) {
  if (row.status === 'generating') return '等待出题'
  if (row.status === 'ready') return '进入作答'
  return '继续答题'
}

function enterSession(row: any) {
  router.push(`/student/interview/${row.id}`)
}

function stopPoll() {
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = undefined
  }
}

function schedulePoll() {
  stopPoll()
  if (!needsPoll.value) return
  pollTimer = window.setTimeout(() => load(false), 3000)
}

async function load(showLoading = true) {
  if (showLoading) loading.value = true
  try {
    const res: any = await api.listInterviews()
    items.value = res.data.items || []
  } catch (e: any) {
    if (showLoading) ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
    schedulePoll()
  }
}

function onVisible() {
  if (document.visibilityState === 'visible') load(false)
}

watch(needsPoll, (v) => {
  if (v) schedulePoll()
  else stopPoll()
})

onMounted(() => {
  load(true)
  document.addEventListener('visibilitychange', onVisible)
  window.addEventListener('focus', onVisible)
})

onUnmounted(() => {
  stopPoll()
  document.removeEventListener('visibilitychange', onVisible)
  window.removeEventListener('focus', onVisible)
})
</script>

<style scoped>
.head { display: flex; align-items: center; justify-content: space-between; }
.hint { color: #9ca3af; font-size: 12px; }
</style>
