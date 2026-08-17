<template>
  <div class="page-card">
    <h2 class="page-title">我的简历</h2>
    <el-alert
      v-if="resume?.status === 'parsing'"
      type="info"
      show-icon
      :closable="false"
      title="简历解析中，请稍候…"
      style="margin-bottom: 16px"
    />
    <el-alert
      v-else-if="!resume || resume.status !== 'completed'"
      type="warning"
      show-icon
      :closable="false"
      title="请先上传并解析简历后再开始面试"
      style="margin-bottom: 16px"
    />
    <div v-if="resume" class="info" v-loading="resume.status === 'parsing'">
      <p><b>文件名：</b>{{ resume.file_name }}</p>
      <p>
        <b>状态：</b>
        <el-tag :type="statusType(resume.status)">{{ statusText(resume.status) }}</el-tag>
      </p>
      <p v-if="resume.error_message"><b>失败原因：</b>{{ resume.error_message }}</p>
      <template v-if="resume.status === 'completed'">
        <p><b>技术栈：</b>{{ (resume.tech_stack || []).join('、') || '—' }}</p>
        <p><b>教育背景：</b>{{ resume.education || '—' }}</p>
        <p><b>工作经历：</b>{{ resume.work_experience || '—' }}</p>
        <p><b>项目数：</b>{{ (resume.projects || []).length }}</p>
        <p><b>摘要：</b>{{ resume.summary || '—' }}</p>
      </template>
    </div>
    <div v-else class="empty">暂无简历</div>

    <div class="actions">
      <el-upload
        :show-file-list="false"
        :http-request="onUpload"
        :before-upload="beforeUpload"
        accept=".pdf,.docx,.txt"
        :disabled="uploading || resume?.status === 'parsing'"
      >
        <el-button type="primary" :loading="uploading || resume?.status === 'parsing'">
          {{ resume?.status === 'parsing' ? '解析中…' : resume ? '重新上传' : '上传简历' }}
        </el-button>
      </el-upload>
      <el-button
        type="warning"
        plain
        :disabled="!resume || resume.status !== 'completed' || reviewing"
        :loading="reviewing"
        @click="openReview"
      >
        {{ reviewing ? '分析中…' : '简历分析与优化' }}
      </el-button>
      <el-button
        type="success"
        :disabled="!resume || resume.status !== 'completed'"
        @click="$router.push('/student/interview/new')"
      >
        开始面试
      </el-button>
    </div>

    <div v-if="resume?.status === 'completed'" class="review-box" v-loading="reviewing">
      <div class="review-head">
        <h3>简历分析与优化</h3>
        <el-tag v-if="resume.review_status === 'completed'" type="success" size="small">已完成</el-tag>
        <el-tag v-else-if="resume.review_status === 'failed'" type="danger" size="small">失败</el-tag>
        <el-tag v-else-if="resume.review_status === 'reviewing'" type="warning" size="small">分析中</el-tag>
      </div>
      <p class="hint">
        对照教师上传的岗位优秀简历模版，从整体完整性、岗位匹配、项目深度、成果量化四维分析；优化建议会结合最近 5
        次面试结果。不做总分评定。
      </p>
      <el-alert
        v-if="resume.review_status === 'failed'"
        type="error"
        :closable="false"
        :title="resume.review_error || '分析失败，请稍后重试'"
        style="margin-bottom: 12px"
      />

      <template v-if="review">
        <div class="meta-row">
          <span v-if="review.template_used" class="tpl-tag">
            已对照：{{ review.template_title || review.template_position || '岗位通用模版' }}
          </span>
          <span v-else class="tpl-tag muted">未匹配岗位模版，按通用标准评价</span>
          <span v-if="review.review_position" class="meta">岗位：{{ review.review_position }}</span>
          <span v-if="resume.reviewed_at" class="meta">时间：{{ resume.reviewed_at }}</span>
        </div>

        <section class="section">
          <h4>一、简历分析</h4>
          <ResumeRadarChart
            :scores="review.dimension_scores || {}"
            :analyses="review.dimension_analysis || {}"
          />
          <p class="analysis-summary">
            <b>分析意见：</b>{{ review.analysis_summary || review.summary || '—' }}
          </p>
        </section>

        <section class="section">
          <h4>二、简历优化建议</h4>
          <ul v-if="(review.suggestions || []).length">
            <li v-for="(s, i) in review.suggestions" :key="'g' + i">{{ s }}</li>
          </ul>
          <el-empty v-else description="暂无优化建议" :image-size="48" />

          <div v-if="(review.interview_based_suggestions || []).length" class="sub-block">
            <b>结合近 {{ review.recent_interview_count || 5 }} 次面试的建议</b>
            <ul>
              <li v-for="(s, i) in review.interview_based_suggestions" :key="'i' + i">{{ s }}</li>
            </ul>
          </div>
          <p v-else class="meta">暂无可用面试记录；完成面试后再次分析，可获得更贴近薄弱点的优化建议。</p>
        </section>
      </template>
      <el-empty
        v-else-if="!reviewing && resume.review_status !== 'failed'"
        description="点击「简历分析与优化」并选择岗位后开始"
        :image-size="64"
      />
    </div>

    <el-dialog v-model="reviewVisible" title="选择分析岗位" width="480px">
      <p class="dlg-tip">将按所选岗位匹配教师提供的通用模版进行分析与优化。</p>
      <el-form label-width="90px">
        <el-form-item label="目标岗位" required>
          <el-select
            v-model="reviewPosition"
            filterable
            allow-create
            default-first-option
            placeholder="从模版岗位中选择，或自行输入"
            style="width: 100%"
          >
            <el-option
              v-for="t in positionTemplates"
              :key="t.id"
              :label="`${t.position}${t.title ? ' · ' + t.title : ''}`"
              :value="t.position"
            />
            <el-option
              v-for="p in profilePositions"
              :key="'p-' + p"
              :label="p + '（个人资料）'"
              :value="p"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <el-alert
        v-if="!positionTemplates.length"
        type="warning"
        :closable="false"
        title="本班讲师暂未上传岗位通用模版，将按通用标准分析。"
        style="margin-bottom: 8px"
      />
      <template #footer>
        <el-button @click="reviewVisible = false">取消</el-button>
        <el-button type="primary" :loading="reviewing" @click="confirmReview">开始分析</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import { useUserStore } from '@/stores/user'
import ResumeRadarChart from '@/components/ResumeRadarChart.vue'

const store = useUserStore()
const resume = ref<any>(null)
const uploading = ref(false)
const reviewing = ref(false)
const reviewVisible = ref(false)
const reviewPosition = ref('')
const positionTemplates = ref<any[]>([])
let poller: number | undefined
let reviewPoller: number | undefined

const profilePositions = computed(() => store.user?.target_positions || [])
const review = computed(() => resume.value?.review_result || null)

function statusText(s: string) {
  return ({ pending: '待处理', parsing: '解析中', completed: '已解析', failed: '失败' } as any)[s] || s
}
function statusType(s: string) {
  return ({ completed: 'success', failed: 'danger', parsing: 'warning' } as any)[s] || 'info'
}

function stopPoll() {
  if (poller) {
    clearTimeout(poller)
    poller = undefined
  }
}

function stopReviewPoll() {
  if (reviewPoller) {
    clearTimeout(reviewPoller)
    reviewPoller = undefined
  }
}

function startPoll(resumeId: number) {
  stopPoll()
  const tick = async () => {
    try {
      const res: any = await api.parseResumeStatus(resumeId)
      resume.value = res.data
      if (res.data.status === 'parsing' || res.data.status === 'pending') {
        poller = window.setTimeout(tick, 2000)
        return
      }
      if (res.data.status === 'completed') {
        ElMessage.success('简历解析成功')
      } else if (res.data.status === 'failed') {
        ElMessage.error(res.data.error_message || '解析失败')
      }
    } catch (e: any) {
      ElMessage.error(e.message || '查询解析状态失败')
    }
  }
  poller = window.setTimeout(tick, 1500)
}

function startReviewPoll(resumeId: number) {
  stopReviewPoll()
  reviewing.value = true
  const tick = async () => {
    try {
      const res: any = await api.parseResumeStatus(resumeId)
      resume.value = res.data
      const st = res.data.review_status
      if (st === 'reviewing') {
        reviewPoller = window.setTimeout(tick, 2500)
        return
      }
      reviewing.value = false
      if (st === 'completed') {
        ElMessage.success('简历分析与优化完成')
      } else if (st === 'failed') {
        ElMessage.error(res.data.review_error || '分析失败')
      }
    } catch (e: any) {
      reviewing.value = false
      ElMessage.error(e.message || '查询分析状态失败')
    }
  }
  reviewPoller = window.setTimeout(tick, 2000)
}

async function loadTemplates() {
  try {
    const res: any = await api.listPositionTemplates()
    positionTemplates.value = res.data || []
  } catch {
    positionTemplates.value = []
  }
}

async function load() {
  await Promise.all([loadTemplates(), store.fetchMe?.() || Promise.resolve()])
  const res: any = await api.currentResume()
  resume.value = res.data
  if (res.data && (res.data.status === 'parsing' || res.data.status === 'pending')) {
    startPoll(res.data.id)
  }
  if (res.data?.review_status === 'reviewing') {
    startReviewPoll(res.data.id)
  }
}

const MAX_RESUME_MB = 10

function beforeUpload(file: File) {
  const ok = file.size <= MAX_RESUME_MB * 1024 * 1024
  if (!ok) ElMessage.error(`文件大小不能超过 ${MAX_RESUME_MB}MB`)
  return ok
}

async function onUpload(option: any) {
  uploading.value = true
  stopPoll()
  stopReviewPoll()
  reviewing.value = false
  try {
    const res: any = await api.uploadResume(option.file)
    resume.value = res.data
    ElMessage.success('上传成功')
    if (res.data.status === 'parsing' || res.data.status === 'pending') {
      startPoll(res.data.id)
    } else if (res.data.status === 'completed') {
      ElMessage.success('简历解析成功')
    } else if (res.data.status === 'failed') {
      ElMessage.error(res.data.error_message || '解析失败')
    }
  } catch (e: any) {
    ElMessage.error(e.message || '上传失败')
  } finally {
    uploading.value = false
  }
}

async function openReview() {
  if (!resume.value?.id) return
  await loadTemplates()
  reviewPosition.value =
    positionTemplates.value[0]?.position ||
    profilePositions.value[0] ||
    store.user?.target_position ||
    ''
  reviewVisible.value = true
}

async function confirmReview() {
  if (!resume.value?.id) return
  if (!reviewPosition.value.trim()) {
    ElMessage.warning('请选择或输入目标岗位')
    return
  }
  reviewing.value = true
  reviewVisible.value = false
  try {
    const res: any = await api.reviewResume(resume.value.id, reviewPosition.value.trim())
    resume.value = res.data
    if (res.data.review_status === 'reviewing') {
      startReviewPoll(res.data.id)
    } else if (res.data.review_status === 'completed') {
      reviewing.value = false
      ElMessage.success('简历分析与优化完成')
    } else {
      reviewing.value = false
    }
  } catch (e: any) {
    reviewing.value = false
    ElMessage.error(e.message || '发起分析失败')
  }
}

onMounted(load)
onUnmounted(() => {
  stopPoll()
  stopReviewPoll()
})
</script>

<style scoped>
.info p {
  margin: 8px 0;
  line-height: 1.6;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 20px;
}
.empty {
  color: #9ca3af;
  margin: 24px 0;
}
.review-box {
  margin-top: 28px;
  padding-top: 20px;
  border-top: 1px solid #e5e7eb;
  min-height: 120px;
}
.review-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}
.review-head h3 {
  margin: 0;
  font-size: 16px;
}
.hint {
  color: #6b7280;
  font-size: 13px;
  margin: 0 0 12px;
}
.dlg-tip {
  margin: 0 0 12px;
  color: #6b7280;
  font-size: 13px;
}
.meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 16px;
}
.tpl-tag {
  font-size: 12px;
  color: #0f766e;
  background: #ecfdf5;
  padding: 2px 8px;
  border-radius: 4px;
}
.tpl-tag.muted {
  color: #6b7280;
  background: #f3f4f6;
}
.meta {
  color: #9ca3af;
  font-size: 12px;
}
.section {
  margin-bottom: 20px;
}
.section h4 {
  margin: 0 0 12px;
  font-size: 15px;
  color: #111827;
}
.analysis-summary {
  margin: 16px 0 0;
  line-height: 1.7;
  white-space: pre-wrap;
  color: #374151;
}
.section ul {
  margin: 8px 0 0;
  padding-left: 1.2em;
  line-height: 1.7;
}
.sub-block {
  margin-top: 14px;
}
.teacher-score {
  margin-top: 12px;
  padding: 10px 12px;
  background: #fffbeb;
  border-radius: 8px;
  color: #92400e;
}
</style>
