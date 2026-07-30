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
      <p><b>状态：</b>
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
          {{ resume?.status === 'parsing' ? '解析中…' : (resume ? '重新上传' : '上传简历') }}
        </el-button>
      </el-upload>
      <el-button
        type="success"
        :disabled="!resume || resume.status !== 'completed'"
        @click="$router.push('/student/interview/new')"
      >开始面试</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'

const resume = ref<any>(null)
const uploading = ref(false)
let poller: number | undefined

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

async function load() {
  const res: any = await api.currentResume()
  resume.value = res.data
  if (res.data && (res.data.status === 'parsing' || res.data.status === 'pending')) {
    startPoll(res.data.id)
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

onMounted(load)
onUnmounted(stopPoll)
</script>

<style scoped>
.info p { margin: 8px 0; line-height: 1.6; }
.actions { display: flex; gap: 12px; margin-top: 20px; }
.empty { color: #9ca3af; margin: 24px 0; }
</style>
