<template>
  <div class="page-card">
    <div class="head">
      <h2 class="page-title">班级学员</h2>
      <div class="actions">
        <el-button @click="openImport">批量导入</el-button>
        <el-button type="primary" @click="visible=true">添加学员</el-button>
      </div>
    </div>
    <el-table :data="list" stripe>
      <el-table-column prop="real_name" label="姓名" width="120" />
      <el-table-column prop="username" label="账号" width="160" />
      <el-table-column prop="phone" label="手机号" width="140" />
      <el-table-column label="目标岗位" min-width="180">
        <template #default="{ row }">
          {{ (row.target_positions || []).join('、') || row.target_position || '—' }}
        </template>
      </el-table-column>
      <el-table-column prop="practice_count" label="练习次数" width="100" />
      <el-table-column prop="exam_count" label="考核次数" width="100" />
      <el-table-column prop="latest_interview_at" label="最近面试" width="180" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">{{ row.status === 1 ? '正常' : '禁用' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="260">
        <template #default="{ row }">
          <el-button link type="primary" @click="$router.push(`/teacher/students/${row.id}`)">详情</el-button>
          <el-button link @click="resetPwd(row)">重置密码</el-button>
          <el-button link type="danger" @click="toggle(row)">{{ row.status === 1 ? '禁用' : '启用' }}</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="visible" title="添加学员" width="520px">
      <el-form label-width="100px">
        <el-form-item label="姓名" required><el-input v-model="form.real_name" /></el-form-item>
        <el-form-item label="身份证号" required><el-input v-model="form.id_card" /></el-form-item>
        <el-form-item label="手机号"><el-input v-model="form.phone" placeholder="选填" /></el-form-item>
      </el-form>
      <el-alert
        type="info"
        :closable="false"
        title="账号=班级名称+姓名拼音首字母；初始密码=身份证后六位。目标岗位由学员在个人资料中自行维护（1～3个）。"
      />
      <template #footer>
        <el-button @click="visible=false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="create">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="importVisible" title="批量导入学员" width="560px">
      <el-alert
        type="info"
        :closable="false"
        style="margin-bottom: 12px"
        title="请先下载模板，按「序号、姓名、班级、身份证号」填写后上传。账号=班级名称+姓名首字母，密码=身份证后六位。"
      />
      <div class="import-row">
        <el-button @click="downloadTemplate">下载导入模板</el-button>
        <el-upload
          :show-file-list="false"
          :http-request="onImport"
          accept=".xlsx,.xlsm"
          :disabled="importing"
        >
          <el-button type="primary" :loading="importing">选择 Excel 并导入</el-button>
        </el-upload>
      </div>
      <div v-if="importResult" class="import-result">
        <p>
          成功 <b>{{ importResult.success_count }}</b> 人，失败
          <b>{{ importResult.failed_count }}</b> 人
        </p>
        <el-table v-if="importResult.failed?.length" :data="importResult.failed" size="small" max-height="220">
          <el-table-column prop="row" label="行号" width="70" />
          <el-table-column prop="real_name" label="姓名" width="100" />
          <el-table-column prop="reason" label="失败原因" />
        </el-table>
        <el-table
          v-if="importResult.success?.length"
          :data="importResult.success"
          size="small"
          max-height="220"
          style="margin-top: 8px"
        >
          <el-table-column prop="real_name" label="姓名" width="100" />
          <el-table-column prop="username" label="生成账号" />
          <el-table-column prop="class_name" label="班级" />
        </el-table>
      </div>
      <template #footer>
        <el-button @click="importVisible=false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api'

const route = useRoute()
const classId = Number(route.params.id)
const list = ref<any[]>([])
const visible = ref(false)
const saving = ref(false)
const importVisible = ref(false)
const importing = ref(false)
const importResult = ref<any>(null)
const form = reactive({ real_name: '', phone: '', id_card: '' })

async function load() {
  const res: any = await api.listStudents(classId)
  list.value = res.data || []
}
function openImport() {
  importResult.value = null
  importVisible.value = true
}
async function downloadTemplate() {
  try {
    await api.downloadStudentImportTemplate()
  } catch (e: any) {
    ElMessage.error(e.message || '下载失败')
  }
}
async function onImport(option: any) {
  importing.value = true
  try {
    const res: any = await api.importStudents(classId, option.file)
    importResult.value = res.data
    ElMessage.success(`导入完成：成功 ${res.data.success_count}，失败 ${res.data.failed_count}`)
    load()
  } catch (e: any) {
    ElMessage.error(e.message || '导入失败')
  } finally {
    importing.value = false
  }
}
async function create() {
  if (!form.real_name.trim()) return ElMessage.warning('请填写姓名')
  if (!form.id_card.trim()) return ElMessage.warning('请填写身份证号')
  saving.value = true
  try {
    const res: any = await api.createStudent(classId, {
      real_name: form.real_name.trim(),
      id_card: form.id_card.trim(),
      phone: form.phone.trim() || undefined,
    })
    ElMessage.success(`创建成功，账号：${res.data.username}（请线下告知初始密码规则）`)
    visible.value = false
    form.real_name = form.phone = form.id_card = ''
    load()
  } catch (e: any) {
    ElMessage.error(e.message || '创建失败')
  } finally {
    saving.value = false
  }
}
async function resetPwd(row: any) {
  await ElMessageBox.confirm('确认重置该学员密码？重置后需学员重新登录并强制改密。', '重置密码')
  await api.patchStudent(row.id, { reset_password: true })
  ElMessage.success('已重置。请线下告知学员：密码已重置为身份证后六位')
}
async function toggle(row: any) {
  await api.patchStudent(row.id, { status: row.status === 1 ? 0 : 1 })
  load()
}
onMounted(load)
</script>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: center; }
.actions { display: flex; gap: 8px; }
.import-row { display: flex; gap: 12px; align-items: center; }
.import-result { margin-top: 16px; }
</style>
