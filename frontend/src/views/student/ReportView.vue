<template>
  <div class="page-card" v-loading="loading && !report">
    <h2 class="page-title">面试报告</h2>
    <el-alert
      v-if="report && (report.status === 'scoring' || !report.status || report.status === 'failed')"
      :type="report.status === 'failed' ? 'error' : 'info'"
      :closable="false"
      :title="report.status === 'failed' ? (report.summary || '评分失败') : '报告生成中，请稍候…系统正在后台评分'"
      style="margin-bottom: 16px"
    />
    <div v-if="report?.can_rescore" class="rescore-bar">
      <el-button type="warning" :loading="rescored" @click="onRescore">重新评分</el-button>
    </div>
    <template v-if="report">
      <el-descriptions :column="2" border>
        <el-descriptions-item label="岗位">{{ report.position }}</el-descriptions-item>
        <el-descriptions-item label="模式">{{ report.exam_mode === 'exam' ? '考核' : '练习' }}</el-descriptions-item>
        <el-descriptions-item label="场次状态">{{ sessionStatusText(report.session_status) }}</el-descriptions-item>
        <el-descriptions-item label="报告状态">{{ reportStatusText(report.status) }}</el-descriptions-item>
        <el-descriptions-item label="总分">{{ report.total_score ?? '—' }}</el-descriptions-item>
        <el-descriptions-item label="维度分">{{ formatDim(report.dimension_scores) }}</el-descriptions-item>
      </el-descriptions>
      <h3>总评</h3>
      <p>{{ report.summary || '—' }}</p>
      <h3>改进建议</h3>
      <p>{{ report.suggestions || '—' }}</p>
      <h3>讲师评语</h3>
      <p>{{ report.teacher_comment || '暂无' }}</p>
      <el-divider />
      <h3>逐题回顾</h3>
      <el-collapse>
        <el-collapse-item v-for="a in report.answers || []" :key="a.seq" :title="`第 ${a.seq} 题（得分：${a.score ?? '—'}）`">
          <p><b>题目：</b>{{ a.question_content }}</p>
          <p><b>作答：</b>{{ a.user_answer || '（未作答）' }}</p>
          <p v-if="a.answer_points"><b>参考要点：</b>{{ a.answer_points }}</p>
          <p><b>点评：</b>{{ a.feedback || '—' }}</p>
        </el-collapse-item>
      </el-collapse>
      <p class="tip">由系统辅助生成，仅供学习参考。</p>
    </template>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import { reportStatusText, sessionStatusText } from '@/utils/status'

const route = useRoute()
const id = Number(route.params.id)
const report = ref<any>(null)
const loading = ref(true)
const rescored = ref(false)
let poller: number | undefined

function formatDim(d: any) {
  if (!d) return '—'
  return Object.entries(d).map(([k, v]) => `${k}:${v}`).join('；')
}

async function load() {
  const res: any = await api.getReport(id)
  report.value = res.data
  loading.value = false
  if (res.data.status === 'scoring') {
    poller = window.setTimeout(load, 3000)
  }
}

async function onRescore() {
  rescored.value = true
  try {
    await api.rescoreInterview(id)
    ElMessage.success('已重新开始评分')
    if (poller) clearTimeout(poller)
    await load()
  } catch (e: any) {
    ElMessage.error(e.message || '重评失败')
  } finally {
    rescored.value = false
  }
}

onMounted(load)
onUnmounted(() => {
  if (poller) clearTimeout(poller)
})
</script>

<style scoped>
h3 { margin: 18px 0 8px; }
p { line-height: 1.7; white-space: pre-wrap; }
.tip { color: #9ca3af; margin-top: 20px; }
.rescore-bar { margin-bottom: 16px; }
</style>
