<template>
  <div class="page-card room" v-loading="booting && phase === 'loading'">
    <div class="top">
      <div>
        <template v-if="phase === 'answering'">
          第 {{ question?.number || '-' }} / {{ question?.total || '-' }} 题
        </template>
        <template v-else-if="phase === 'ready'">题目已就绪</template>
        <template v-else-if="phase === 'generating'">正在出题</template>
        <template v-else>—</template>
      </div>
      <div class="timer" :class="{ danger: phase === 'answering' && remain <= 60 }">
        <template v-if="phase === 'answering'">剩余 {{ formatTime(remain) }}</template>
        <template v-else-if="phase === 'ready'">时长 {{ formatTime(remain) }}</template>
        <template v-else>未开始计时</template>
      </div>
    </div>
    <el-divider />

    <div v-if="phase === 'generating'" class="wait">
      <el-alert type="info" :closable="false" show-icon title="题目生成中，请稍候…" />
    </div>

    <div v-else-if="phase === 'ready'" class="wait">
      <el-alert type="success" :closable="false" show-icon title="题目已就绪" />
      <p class="hint">共 {{ questionCount }} 题 · {{ durationMinutes }} 分钟</p>
      <el-button type="primary" size="large" :loading="starting" @click="startAnswer">
        开始作答
      </el-button>
    </div>

    <div v-else-if="phase === 'answering' && question" class="q">
      <el-tag size="small">{{ question.type === 'hr' ? '人事' : '技术' }}</el-tag>
      <h3>{{ question.content }}</h3>
      <div class="speech-bar">
        <el-button
          v-if="speechSupported"
          :type="speechListening ? 'danger' : 'primary'"
          plain
          @click="toggleSpeech"
        >
          {{ speechListening ? '停止语音输入' : '语音转文字' }}
        </el-button>
        <el-tag v-if="speechListening" type="danger" effect="plain" size="small">识别中…</el-tag>
        <span v-if="!speechSupported" class="speech-tip">当前浏览器不支持语音识别，请使用 Chrome / Edge</span>
        <span v-else-if="!speechSecure" class="speech-tip warn">语音输入需在 HTTPS 环境下使用</span>
      </div>
      <el-alert
        v-if="speechError"
        type="warning"
        :closable="false"
        :title="speechError"
        style="margin-bottom: 10px"
      />
      <el-input
        v-model="answer"
        type="textarea"
        :rows="10"
        placeholder="请输入你的回答"
      />
      <div v-if="speechInterim" class="interim">
        识别中：{{ speechInterim }}
      </div>
      <div class="actions">
        <el-button @click="finishNow">交卷</el-button>
        <el-button
          :disabled="!canGoPrev || submitting || goingPrev"
          :loading="goingPrev"
          @click="prev"
        >
          上一题
        </el-button>
        <el-button type="primary" :loading="submitting" :disabled="goingPrev" @click="next">
          {{ question.number >= question.total ? '提交最后一题并交卷' : '下一题' }}
        </el-button>
      </div>
    </div>
    <el-empty v-else description="场次已结束或暂无题目" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api'
import { useSpeechToText } from '@/composables/useSpeechToText'

const route = useRoute()
const router = useRouter()
const id = Number(route.params.id)
const question = ref<any>(null)
const answer = ref('')
const remain = ref(0)
const submitting = ref(false)
const goingPrev = ref(false)
const starting = ref(false)
const booting = ref(true)
const examMode = ref('practice')
const phase = ref<'loading' | 'generating' | 'ready' | 'answering'>('loading')
const questionCount = ref(0)
const durationMinutes = ref(0)
/** 主动交卷/跳转报告时跳过 leave 处理 */
const leavingIntentionally = ref(false)
let timer: number | undefined
let pollTimer: number | undefined
const examActiveKey = `exam_active_${id}`

/** 第 2 题及以后可返回；不依赖后端 can_prev，避免旧响应缺字段导致一直禁用 */
const canGoPrev = computed(() => Number(question.value?.number || 0) > 1)

const {
  supported: speechSupported,
  secureContext: speechSecure,
  listening: speechListening,
  interimText: speechInterim,
  errorText: speechError,
  start: startSpeech,
  stop: stopSpeech,
  abort: abortSpeech,
} = useSpeechToText({
  lang: 'zh-CN',
  onFinal: (text) => {
    const chunk = text.trim()
    if (!chunk) return
    if (!answer.value) {
      answer.value = chunk
      return
    }
    const prev = answer.value.replace(/\s+$/, '')
    const needSpace = /[A-Za-z0-9]$/.test(prev) && /^[A-Za-z0-9]/.test(chunk)
    answer.value = `${prev}${needSpace ? ' ' : ''}${chunk}`
  },
})

function toggleSpeech() {
  if (speechListening.value) {
    stopSpeech()
    return
  }
  startSpeech()
}

function markExamActive() {
  if (examMode.value === 'exam') sessionStorage.setItem(examActiveKey, '1')
}
function clearExamActive() {
  sessionStorage.removeItem(examActiveKey)
}

function formatTime(sec: number) {
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

async function goReport() {
  leavingIntentionally.value = true
  clearExamActive()
  abortSpeech()
  if (timer) {
    clearInterval(timer)
    timer = undefined
  }
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = undefined
  }
  await router.replace(`/student/interview/${id}/report`)
}

async function enterAnswering(remaining?: number, current?: any) {
  phase.value = 'answering'
  if (current) question.value = current
  else {
    const res: any = await api.currentQuestion(id)
    question.value = res.data.question
    remain.value = res.data.remaining_seconds || 0
  }
  if (typeof remaining === 'number') remain.value = remaining
  answer.value = question.value?.user_answer || ''
  abortSpeech()
  booting.value = false
  if (!timer) tick()
}

async function load() {
  const detail: any = await api.interviewDetail(id)
  examMode.value = detail.data.exam_mode
  questionCount.value = detail.data.question_count || 0
  durationMinutes.value = detail.data.duration_minutes || 0
  remain.value = detail.data.remaining_seconds || durationMinutes.value * 60

  if (detail.data.status === 'generating') {
    if (detail.data.exam_mode === 'exam') markExamActive()
    phase.value = 'generating'
    booting.value = false
    pollTimer = window.setTimeout(load, 2000)
    return
  }
  if (detail.data.status === 'generate_failed') {
    ElMessage.error('出题失败，请返回重新开始')
    leavingIntentionally.value = true
    clearExamActive()
    router.replace('/student/interview/new')
    return
  }
  if (detail.data.status === 'ready') {
    if (detail.data.exam_mode === 'exam') markExamActive()
    phase.value = 'ready'
    booting.value = false
    return
  }
  // 考核不可续答：已禁止续答则直接看报告
  if (detail.data.exam_mode === 'exam' && detail.data.status === 'in_progress' && !detail.data.allow_resume) {
    ElMessage.warning('考核已中途退出，不可续答')
    await goReport()
    return
  }
  // 考核：无本页会话标记视为关闭后再进，自动交卷禁止续答（刷新保留 sessionStorage 可继续）
  if (
    detail.data.exam_mode === 'exam' &&
    detail.data.status === 'in_progress' &&
    !sessionStorage.getItem(examActiveKey)
  ) {
    try {
      await api.leaveInterview(id)
    } catch {
      // ignore
    }
    ElMessage.warning('考核不可中途退出后续答，已自动交卷')
    await goReport()
    return
  }
  if (detail.data.exam_mode === 'exam') markExamActive()

  if (detail.data.status === 'in_progress') {
    await enterAnswering(detail.data.remaining_seconds)
    return
  }

  await goReport()
}

async function startAnswer() {
  starting.value = true
  try {
    const res: any = await api.startInterview(id)
    await enterAnswering(res.data.remaining_seconds, res.data.current)
  } catch (e: any) {
    ElMessage.error(e.message || '开始作答失败')
  } finally {
    starting.value = false
  }
}

function tick() {
  if (timer) return
  timer = window.setInterval(async () => {
    if (remain.value > 0) remain.value -= 1
    if (remain.value <= 0) {
      clearInterval(timer)
      timer = undefined
      ElMessage.warning('时间到，已强制收卷')
      await api.finishInterview(id)
      await goReport()
    }
  }, 1000)
}

async function next() {
  if (!question.value) return
  abortSpeech()
  submitting.value = true
  try {
    const res: any = await api.submitAnswer(id, {
      question_uuid: question.value.uuid,
      answer: answer.value,
    })
    if (res.data.finished) {
      await goReport()
      return
    }
    remain.value = res.data.remaining_seconds
    question.value = res.data.current
    answer.value = res.data.current?.user_answer || ''
  } catch (e: any) {
    ElMessage.error(e.message || '提交失败')
  } finally {
    submitting.value = false
  }
}

async function prev() {
  if (!question.value || !canGoPrev.value) return
  abortSpeech()
  goingPrev.value = true
  try {
    const res: any = await api.prevQuestion(id, {
      question_uuid: question.value.uuid,
      answer: answer.value,
    })
    remain.value = res.data.remaining_seconds
    question.value = res.data.current
    answer.value = res.data.current?.user_answer || ''
  } catch (e: any) {
    ElMessage.error(e.message || '返回上一题失败')
  } finally {
    goingPrev.value = false
  }
}

async function finishNow() {
  abortSpeech()
  await ElMessageBox.confirm('确认交卷？未答题目将按空答处理。', '提示')
  await api.finishInterview(id)
  await goReport()
}

onBeforeRouteLeave(async (to, _from, next) => {
  if (leavingIntentionally.value) {
    next()
    return
  }
  const toReport = String(to.path).includes(`/student/interview/${id}/report`)
  // 仅考核「已开始作答」后离开才自动交卷
  if (examMode.value === 'exam' && phase.value === 'answering' && !toReport) {
    clearExamActive()
    try {
      await api.leaveInterview(id)
      ElMessage.warning('已离开考核，系统已自动交卷且不可续答')
    } catch {
      // ignore
    }
  }
  next()
})

onMounted(async () => {
  try {
    await load()
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
    booting.value = false
  }
})

onUnmounted(() => {
  abortSpeech()
  if (timer) clearInterval(timer)
  if (pollTimer) clearTimeout(pollTimer)
})
</script>

<style scoped>
.top { display: flex; justify-content: space-between; font-weight: 600; }
.timer { color: #2563eb; }
.timer.danger { color: #dc2626; }
.q h3 { line-height: 1.6; margin: 12px 0 16px; }
.speech-bar { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }
.speech-tip { color: #6b7280; font-size: 12px; }
.speech-tip.warn { color: #b45309; }
.interim { margin-top: 8px; color: #9ca3af; font-size: 13px; line-height: 1.5; }
.actions { margin-top: 16px; display: flex; gap: 12px; justify-content: flex-end; }
.wait { text-align: center; padding: 24px 8px 8px; }
.wait .hint { color: #6b7280; margin: 16px 0 24px; line-height: 1.6; }
</style>
