<template>
  <div class="page-card">
    <h2 class="page-title">学员详情</h2>

    <h3>基本信息</h3>
    <div class="resume-box" style="margin-bottom: 16px">
      <p><b>姓名：</b>{{ profile.real_name || '—' }}</p>
      <p><b>目标岗位：</b>{{ (profile.target_positions || []).join('、') || '—' }}</p>
    </div>

    <h3>简历解析结果</h3>
    <div v-loading="resumeLoading" class="resume-box">
      <el-empty v-if="!resumeLoading && !resume" description="该学员暂无简历" :image-size="64" />
      <template v-else-if="resume">
        <p><b>文件名：</b>{{ resume.file_name }}</p>
        <p><b>状态：</b>{{ resumeStatusText(resume.status) }}</p>
        <p v-if="resume.error_message"><b>失败原因：</b>{{ resume.error_message }}</p>
        <template v-if="resume.status === 'completed'">
          <p><b>技术栈：</b>{{ (resume.tech_stack || []).join('、') || '—' }}</p>
          <p><b>教育背景：</b>{{ resume.education || '—' }}</p>
          <p><b>工作经历：</b>{{ resume.work_experience || '—' }}</p>
          <p><b>项目数：</b>{{ (resume.projects || []).length }}</p>
          <p><b>摘要：</b>{{ resume.summary || '—' }}</p>
        </template>
      </template>
    </div>

    <el-divider />
    <h3>面试记录</h3>
    <el-table :data="pagedItems" stripe>
      <el-table-column label="序号" width="70">
        <template #default="{ $index }">
          {{ items.length - ((page - 1) * pageSize + $index) }}
        </template>
      </el-table-column>
      <el-table-column prop="position" label="岗位" />
      <el-table-column label="模式" width="90">
        <template #default="{ row }">{{ examModeText(row.exam_mode) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="120">
        <template #default="{ row }">{{ sessionStatusText(row.status) }}</template>
      </el-table-column>
      <el-table-column prop="total_score" label="总分" width="90" />
      <el-table-column prop="created_at" label="时间" width="180" />
      <el-table-column label="操作" width="200">
        <template #default="{ row }">
          <el-button link type="primary" @click="openReport(row)">查看/点评</el-button>
        </template>
      </el-table-column>
    </el-table>
    <div v-if="items.length" class="pager">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :page-sizes="[5, 10, 20, 50]"
        :total="items.length"
        layout="total, sizes, prev, pager, next, jumper"
        background
      />
    </div>

    <el-divider />
    <InterviewAnalyticsPanel
      :key="studentId"
      title="面试数据分析"
      hint="基于该学员近期面试记录，展示成绩变化、题型差距与作答纪律"
      :loader="loadStudentAnalytics"
    />

    <el-drawer v-model="drawer" title="报告与评语" size="60%">
      <div v-if="report" class="report">
        <p><b>岗位：</b>{{ report.position || '—' }}　<b>模式：</b>{{ examModeText(report.exam_mode) }}</p>
        <p><b>总分：</b>{{ report.total_score ?? '—' }}（报告状态：{{ reportStatusText(report.status) }}）</p>
        <p><b>场次状态：</b>{{ sessionStatusText(report.session_status) }}</p>
        <p v-if="report.dimension_scores"><b>维度分：</b>{{ formatDim(report.dimension_scores) }}</p>
        <p><b>总评：</b>{{ report.summary || '—' }}</p>
        <p><b>建议：</b>{{ report.suggestions || '—' }}</p>
        <el-button
          v-if="report.can_rescore"
          type="warning"
          size="small"
          style="margin-bottom: 12px"
          :loading="rescored"
          @click="onRescore"
        >
          重新评分
        </el-button>

        <el-divider content-position="left">逐题作答</el-divider>
        <el-empty
          v-if="!(report.answers && report.answers.length)"
          description="暂无题目作答数据"
          :image-size="48"
        />
        <el-collapse v-else>
          <el-collapse-item
            v-for="a in report.answers"
            :key="a.seq"
            :title="`第 ${a.seq} 题（${a.question_type === 'hr' ? '人事' : '技术'}，得分：${a.score ?? '—'}）`"
            :name="a.seq"
          >
            <p><b>题目：</b>{{ a.question_content }}</p>
            <p><b>作答：</b>{{ a.user_answer || '（未作答）' }}</p>
            <p v-if="a.answer_points"><b>参考要点：</b>{{ a.answer_points }}</p>
            <p><b>点评：</b>{{ a.feedback || '—' }}</p>
          </el-collapse-item>
        </el-collapse>

        <el-divider content-position="left">讲师评语</el-divider>
        <el-input v-model="comment" type="textarea" :rows="4" placeholder="填写讲师评语" />
        <el-button type="primary" style="margin-top:12px" :disabled="!report.report_id" @click="saveComment">保存评语</el-button>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import { examModeText, reportStatusText, sessionStatusText } from '@/utils/status'
import InterviewAnalyticsPanel from '@/components/InterviewAnalyticsPanel.vue'

const route = useRoute()
const studentId = Number(route.params.id)
const items = ref<any[]>([])
const page = ref(1)
const pageSize = ref(10)
const resume = ref<any>(null)
const resumeLoading = ref(true)
const profile = ref<{
  username?: string
  real_name?: string
  phone?: string
  target_positions?: string[]
}>({})
const drawer = ref(false)
const report = ref<any>(null)
const comment = ref('')
const rescored = ref(false)
const currentSessionId = ref<number | null>(null)

const pagedItems = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return items.value.slice(start, start + pageSize.value)
})

watch(pageSize, () => {
  page.value = 1
})

function loadStudentAnalytics() {
  return api.studentInterviewAnalytics(studentId, { limit: 10 })
}

function resumeStatusText(s: string) {
  return ({ pending: '待处理', parsing: '解析中', completed: '已解析', failed: '失败' } as any)[s] || s
}

function formatDim(d: any) {
  if (!d) return '—'
  return Object.entries(d).map(([k, v]) => `${k}:${v}`).join('；')
}

async function load() {
  const [iv, rv, uv]: any[] = await Promise.all([
    api.studentInterviews(studentId),
    api.studentResume(studentId),
    api.studentDetail(studentId),
  ])
  items.value = iv.data || []
  resume.value = rv.data
  profile.value = uv.data || {}
  resumeLoading.value = false
}
async function openReport(row: any) {
  currentSessionId.value = row.id
  const res: any = await api.getReport(row.id)
  report.value = res.data
  comment.value = res.data.teacher_comment || ''
  drawer.value = true
}
async function onRescore() {
  if (!currentSessionId.value) return
  rescored.value = true
  try {
    await api.rescoreInterview(currentSessionId.value)
    ElMessage.success('已重新开始评分')
    const res: any = await api.getReport(currentSessionId.value)
    report.value = res.data
  } catch (e: any) {
    ElMessage.error(e.message || '重评失败')
  } finally {
    rescored.value = false
  }
}
async function saveComment() {
  if (!report.value?.report_id) return
  await api.teacherComment(report.value.report_id, comment.value)
  ElMessage.success('评语已保存')
}
onMounted(load)
</script>

<style scoped>
h3 { margin: 0 0 12px; font-size: 16px; }
.resume-box p,
.report p { line-height: 1.7; margin: 6px 0; white-space: pre-wrap; }
.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}
</style>
