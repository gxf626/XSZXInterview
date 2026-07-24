<template>
  <div class="page-card" v-loading="loading" :element-loading-text="loadingText">
    <h2 class="page-title">开始新的模拟面试</h2>
    <el-alert
      v-if="!resume || resume.status !== 'completed'"
      type="error"
      :closable="false"
      :title="resume?.status === 'parsing' ? '简历正在解析中，请稍后再开始面试' : '尚未检测到有效简历，请先上传'"
      style="margin-bottom: 16px"
    />
    <el-alert
      v-if="generating"
      type="info"
      :closable="false"
      title="题目正在后台生成中，请稍候，生成完成后将自动进入答题页…"
      style="margin-bottom: 16px"
    />
    <el-form label-width="110px" style="max-width: 640px">
      <el-form-item label="使用简历">
        <span v-if="resume?.status === 'completed'">{{ resume.file_name }}（已解析）</span>
        <span v-else-if="resume">{{ resume.file_name }}（{{ resume.status === 'parsing' ? '解析中' : '不可用' }}）</span>
        <span v-else>无</span>
        <el-button link type="primary" @click="$router.push('/student/resume')">更换</el-button>
      </el-form-item>
      <el-form-item label="模式">
        <el-radio-group v-model="form.exam_mode" :disabled="loading">
          <el-radio-button value="practice">练习</el-radio-button>
          <el-radio-button value="exam">考核</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="面试类型">
        <el-radio-group v-model="form.interview_type" :disabled="loading">
          <el-radio-button value="tech">技术面</el-radio-button>
          <el-radio-button value="hr">人事面</el-radio-button>
          <el-radio-button value="mixed">综合</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="目标岗位">
        <div style="width: 100%">
          <el-select
            v-if="positionOptions.length"
            v-model="form.position"
            filterable
            allow-create
            default-first-option
            placeholder="从个人资料中选择，或输入新岗位"
            style="width: 100%"
            :disabled="loading"
          >
            <el-option v-for="p in positionOptions" :key="p" :label="p" :value="p" />
          </el-select>
          <el-input
            v-else
            v-model="form.position"
            placeholder="如：Java后端开发工程师"
            :disabled="loading"
          />
          <div class="pos-tip">
            可在
            <el-button link type="primary" @click="$router.push('/student/profile')">个人资料</el-button>
            中维护 1～3 个常用目标岗位
          </div>
        </div>
      </el-form-item>
      <el-form-item label="难度">
        <el-radio-group v-model="form.difficulty" :disabled="loading">
          <el-radio-button :value="1">简单</el-radio-button>
          <el-radio-button :value="2">中等</el-radio-button>
          <el-radio-button :value="3">困难</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="题量">
        <el-input-number v-model="form.question_count" :min="5" :max="20" :disabled="loading" />
      </el-form-item>
      <el-form-item label="时长（分钟）">
        <el-input-number v-model="form.duration_minutes" :min="15" :max="60" :disabled="loading" />
      </el-form-item>
      <el-alert type="info" :closable="false" title="系统将根据您的简历和岗位生成个性化面试题；练习与考核超时均将强制收卷。" style="margin-bottom:16px" />
      <el-button type="primary" :disabled="!resume || resume.status !== 'completed' || loading" :loading="loading" @click="start">
        {{ generating ? '出题中…' : '开始面试' }}
      </el-button>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const store = useUserStore()
const resume = ref<any>(null)
const loading = ref(false)
const generating = ref(false)
const loadingText = computed(() => (generating.value ? '题目生成中，请稍候…' : '提交中…'))
let poller: number | undefined

const form = reactive({
  exam_mode: 'practice',
  interview_type: 'mixed',
  position: (store.user?.target_positions && store.user.target_positions[0]) || store.user?.target_position || '',
  difficulty: 2,
  question_count: 10,
  duration_minutes: 30,
  resume_id: undefined as number | undefined,
})

const positionOptions = computed(() => store.user?.target_positions || [])

function stopPoll() {
  if (poller) {
    clearTimeout(poller)
    poller = undefined
  }
}

function pollUntilReady(sessionId: number) {
  stopPoll()
  const tick = async () => {
    try {
      const res: any = await api.interviewDetail(sessionId)
      const status = res.data.status
      if (status === 'generating') {
        poller = window.setTimeout(tick, 2000)
        return
      }
      generating.value = false
      loading.value = false
      if (status === 'ready' || status === 'in_progress') {
        ElMessage.success(status === 'ready' ? '题目生成成功，请点击开始作答' : '题目已就绪')
        if (form.exam_mode === 'exam') sessionStorage.setItem(`exam_active_${sessionId}`, '1')
        router.push(`/student/interview/${sessionId}`)
        return
      }
      if (status === 'generate_failed') {
        ElMessage.error('出题失败，请稍后重试')
        return
      }
      ElMessage.warning(`场次状态异常：${status}`)
    } catch (e: any) {
      generating.value = false
      loading.value = false
      ElMessage.error(e.message || '查询出题状态失败')
    }
  }
  poller = window.setTimeout(tick, 1500)
}

onMounted(async () => {
  try {
    await store.fetchMe()
    if (!form.position) {
      form.position = (store.user?.target_positions && store.user.target_positions[0]) || ''
    }
  } catch {
    // ignore
  }
  const res: any = await api.currentResume()
  resume.value = res.data
  if (res.data?.status === 'completed') form.resume_id = res.data.id
})

onUnmounted(stopPoll)

async function start() {
  if (!form.position || form.position.trim().length < 2) {
    ElMessage.warning('请填写目标岗位')
    return
  }
  loading.value = true
  generating.value = false
  stopPoll()
  try {
    const res: any = await api.createInterview({ ...form, position: form.position.trim() })
    const sessionId = res.data.id
    if (res.data.status === 'ready' || res.data.status === 'in_progress') {
      ElMessage.success(res.data.status === 'ready' ? '题目生成成功，请点击开始作答' : '题目已就绪')
      if (form.exam_mode === 'exam') sessionStorage.setItem(`exam_active_${sessionId}`, '1')
      router.push(`/student/interview/${sessionId}`)
      loading.value = false
      return
    }
    generating.value = true
    ElMessage.success('已创建场次，正在后台出题…')
    // 考核：创建后即标记，避免等待出题期间关页再进被误判；离开答题页会清除
    if (form.exam_mode === 'exam') sessionStorage.setItem(`exam_active_${sessionId}`, '1')
    pollUntilReady(sessionId)
  } catch (e: any) {
    loading.value = false
    generating.value = false
    ElMessage.error(e.message || '创建失败')
  }
}
</script>

<style scoped>
.pos-tip { color: #6b7280; font-size: 12px; margin-top: 6px; }
</style>
