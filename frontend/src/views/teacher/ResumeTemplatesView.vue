<template>
  <div class="page-card">
    <div class="head">
      <div>
        <h2 class="page-title">优秀简历模版</h2>
        <p class="page-desc">
          上传优秀简历样本并指定岗位，系统将总结为该岗位的「通用模版」。学员评分时可按岗位选择对照。
        </p>
      </div>
      <el-button type="primary" @click="openUpload">上传样本</el-button>
    </div>

    <el-alert
      type="info"
      :closable="false"
      show-icon
      style="margin-bottom: 16px"
      title="同一岗位仅保留一份启用中的通用模版；再次上传同岗位样本会融合更新并替换为最新启用版本。"
    />

    <el-table :data="list" stripe v-loading="loading" empty-text="暂无模版，请先上传">
      <el-table-column prop="position" label="岗位" min-width="140" />
      <el-table-column prop="title" label="模版标题" min-width="160" />
      <el-table-column prop="file_name" label="样本文件" min-width="140" />
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag size="small" :type="statusType(row.status)">{{ statusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="启用" width="90">
        <template #default="{ row }">
          <el-tag size="small" :type="row.is_active ? 'success' : 'info'">
            {{ row.is_active ? '启用中' : '未启用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="上传时间" width="170" />
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="row.status === 'completed' && !row.is_active"
            link
            type="primary"
            @click="setActive(row, true)"
          >
            启用
          </el-button>
          <el-button v-if="row.is_active" link type="warning" @click="setActive(row, false)">
            停用
          </el-button>
          <el-button link type="danger" @click="onDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="visible" title="上传优秀简历样本" width="520px" @closed="resetForm">
      <el-form label-width="100px">
        <el-form-item label="目标岗位" required>
          <el-input
            v-model="form.position"
            maxlength="64"
            placeholder="如：Java后端开发工程师"
          />
        </el-form-item>
        <el-form-item label="模版标题">
          <el-input v-model="form.title" maxlength="64" placeholder="选填，不填则由系统生成" />
        </el-form-item>
        <el-form-item label="简历样本" required>
          <el-upload
            :auto-upload="false"
            :limit="1"
            accept=".pdf,.docx,.txt"
            :on-change="onFileChange"
            :on-remove="() => (form.file = null)"
          >
            <el-button>选择文件（pdf / docx / txt，≤10MB）</el-button>
          </el-upload>
          <div v-if="form.file" class="file-name">已选：{{ form.file.name }}</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">上传并总结</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadFile } from 'element-plus'
import { api } from '@/api'

const list = ref<any[]>([])
const loading = ref(false)
const visible = ref(false)
const saving = ref(false)
let poller: number | undefined

const form = reactive<{
  position: string
  title: string
  file: File | null
}>({
  position: '',
  title: '',
  file: null,
})

function statusText(s: string) {
  return ({ pending: '待处理', parsing: '总结中', completed: '已就绪', failed: '失败' } as any)[s] || s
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

function maybePoll() {
  stopPoll()
  if (!list.value.some((x) => x.status === 'parsing' || x.status === 'pending')) return
  poller = window.setTimeout(async () => {
    await load(false)
    maybePoll()
  }, 2500)
}

async function load(showLoading = true) {
  if (showLoading) loading.value = true
  try {
    const tr: any = await api.listResumeTemplates()
    list.value = tr.data || []
    maybePoll()
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

function openUpload() {
  resetForm()
  visible.value = true
}

function resetForm() {
  form.position = ''
  form.title = ''
  form.file = null
}

function onFileChange(file: UploadFile) {
  form.file = (file.raw as File) || null
}

async function submit() {
  if (!form.position.trim() || form.position.trim().length < 2) {
    ElMessage.warning('请填写目标岗位（至少 2 个字）')
    return
  }
  if (!form.file) {
    ElMessage.warning('请选择简历样本文件')
    return
  }
  if (form.file.size > 10 * 1024 * 1024) {
    ElMessage.error('文件大小不能超过 10MB')
    return
  }
  saving.value = true
  try {
    await api.uploadResumeTemplate(form.file, {
      position: form.position.trim(),
      title: form.title.trim() || undefined,
    })
    ElMessage.success('上传成功，正在按岗位总结通用模版…')
    visible.value = false
    await load()
  } catch (e: any) {
    ElMessage.error(e.message || '上传失败')
  } finally {
    saving.value = false
  }
}

async function setActive(row: any, active: boolean) {
  try {
    await api.setResumeTemplateActive(row.id, active)
    ElMessage.success(active ? '已启用' : '已停用')
    await load(false)
  } catch (e: any) {
    ElMessage.error(e.message || '操作失败')
  }
}

async function onDelete(row: any) {
  try {
    await ElMessageBox.confirm(`确认删除「${row.position || row.title}」模版？`, '提示', {
      type: 'warning',
    })
    await api.deleteResumeTemplate(row.id)
    ElMessage.success('已删除')
    await load(false)
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e.message || '删除失败')
  }
}

onMounted(load)
onUnmounted(stopPoll)
</script>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 16px;
}
.page-desc {
  margin: 6px 0 0;
  color: #6b7280;
  font-size: 13px;
}
.file-name {
  margin-top: 8px;
  font-size: 13px;
  color: #6b7280;
}
</style>
