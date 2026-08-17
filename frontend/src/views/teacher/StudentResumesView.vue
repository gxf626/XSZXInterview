<template>
  <div class="page-card">
    <div class="head">
      <h2 class="page-title">学员简历</h2>
      <el-button link type="primary" :loading="loading" @click="load">刷新</el-button>
    </div>
    <p class="hint">查看名下学员的有效简历，并可对某次「分析与优化」结果评分。</p>

    <el-table :data="list" stripe v-loading="loading">
      <el-table-column prop="student_name" label="学员" width="110" />
      <el-table-column prop="class_name" label="班级" width="140" />
      <el-table-column prop="file_name" label="简历文件" min-width="160" show-overflow-tooltip />
      <el-table-column label="分析状态" width="110">
        <template #default="{ row }">{{ reviewStatusText(row.review_status) }}</template>
      </el-table-column>
      <el-table-column label="分析岗位" min-width="140">
        <template #default="{ row }">
          {{ row.review_result?.review_position || '—' }}
        </template>
      </el-table-column>
      <el-table-column label="讲师评分" width="100">
        <template #default="{ row }">
          {{ row.teacher_opt_score != null ? row.teacher_opt_score : '—' }}
        </template>
      </el-table-column>
      <el-table-column prop="updated_at" label="更新时间" width="170" />
      <el-table-column label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDetail(row)">查看</el-button>
          <el-button
            link
            type="warning"
            :disabled="row.review_status !== 'completed'"
            @click="openScore(row)"
          >
            评优化
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-drawer v-model="drawer" title="简历分析与优化" size="60%">
      <div v-if="current" class="detail">
        <p><b>学员：</b>{{ current.student_name }}（{{ current.class_name }}）</p>
        <p><b>文件：</b>{{ current.file_name }}</p>
        <p><b>技术栈：</b>{{ (current.tech_stack || []).join('、') || '—' }}</p>
        <p><b>摘要：</b>{{ current.summary || '—' }}</p>

        <template v-if="current.review_status === 'completed' && review">
          <el-divider content-position="left">分析（四维雷达）</el-divider>
          <ResumeRadarChart
            :scores="review.dimension_scores || {}"
            :analyses="review.dimension_analysis || {}"
          />
          <p class="analysis-summary">
            <b>分析意见：</b>{{ review.analysis_summary || review.summary || '—' }}
          </p>

          <el-divider content-position="left">优化建议</el-divider>
          <ul v-if="(review.suggestions || []).length">
            <li v-for="(s, i) in review.suggestions" :key="'g' + i">{{ s }}</li>
          </ul>
          <p v-else>—</p>
          <div v-if="(review.interview_based_suggestions || []).length" class="sub-block">
            <b>结合面试的建议</b>
            <ul>
              <li v-for="(s, i) in review.interview_based_suggestions" :key="'i' + i">{{ s }}</li>
            </ul>
          </div>

          <el-divider content-position="left">讲师对优化结果评分</el-divider>
          <p v-if="current.teacher_opt_score != null">
            <b>已评：</b>{{ current.teacher_opt_score }}
            <span v-if="current.teacher_opt_comment"> — {{ current.teacher_opt_comment }}</span>
          </p>
          <el-button type="primary" size="small" @click="openScore(current)">评分 / 修改</el-button>
        </template>
        <el-empty v-else description="该学员尚未完成简历分析与优化" :image-size="64" />
      </div>
    </el-drawer>

    <el-dialog v-model="scoreVisible" title="对优化结果评分" width="440px">
      <el-form label-width="80px">
        <el-form-item label="分数" required>
          <el-input-number v-model="scoreForm.score" :min="0" :max="100" :precision="1" />
        </el-form-item>
        <el-form-item label="评语">
          <el-input v-model="scoreForm.comment" type="textarea" :rows="3" maxlength="1000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="scoreVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveScore">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import ResumeRadarChart from '@/components/ResumeRadarChart.vue'

const list = ref<any[]>([])
const loading = ref(false)
const drawer = ref(false)
const current = ref<any>(null)
const scoreVisible = ref(false)
const saving = ref(false)
const scoreForm = reactive({ score: 80, comment: '', resumeId: 0 })

const review = computed(() => current.value?.review_result || null)

function reviewStatusText(s: string) {
  return (
    ({ idle: '未分析', reviewing: '分析中', completed: '已完成', failed: '失败' } as any)[s] ||
    s ||
    '—'
  )
}

async function load() {
  loading.value = true
  try {
    const res: any = await api.listStudentResumes()
    list.value = res.data || []
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

function openDetail(row: any) {
  current.value = row
  drawer.value = true
}

function openScore(row: any) {
  scoreForm.resumeId = row.id
  scoreForm.score = row.teacher_opt_score != null ? Number(row.teacher_opt_score) : 80
  scoreForm.comment = row.teacher_opt_comment || ''
  scoreVisible.value = true
}

async function saveScore() {
  saving.value = true
  try {
    const res: any = await api.scoreResumeOptimization(scoreForm.resumeId, {
      score: scoreForm.score,
      comment: scoreForm.comment.trim() || undefined,
    })
    ElMessage.success('已保存评分')
    scoreVisible.value = false
    const idx = list.value.findIndex((x) => x.id === scoreForm.resumeId)
    if (idx >= 0) list.value[idx] = res.data
    if (current.value?.id === scoreForm.resumeId) current.value = res.data
  } catch (e: any) {
    ElMessage.error(e.message || '保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.hint {
  color: #6b7280;
  font-size: 13px;
  margin: 0 0 16px;
}
.detail p {
  line-height: 1.7;
  margin: 6px 0;
  white-space: pre-wrap;
}
.analysis-summary {
  margin: 14px 0 0;
  line-height: 1.7;
  white-space: pre-wrap;
  color: #374151;
}
ul {
  margin: 8px 0 0;
  padding-left: 1.2em;
  line-height: 1.7;
}
.sub-block {
  margin-top: 12px;
}
</style>
