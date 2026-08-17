<template>
  <div class="page-card">
    <div class="head">
      <h2 class="page-title">班级学员</h2>
      <div class="actions">
        <el-button @click="openImport">批量导入</el-button>
        <el-button type="primary" @click="visible = true">添加学员</el-button>
      </div>
    </div>

    <div class="stat-row" v-loading="loading">
      <div v-for="item in summaryCards" :key="item.label" class="stat" :class="item.tone">
        <div class="stat-body">
          <div class="stat-num">{{ item.value }}</div>
          <div class="stat-label">{{ item.label }}</div>
        </div>
      </div>
    </div>

    <div class="filter-bar">
      <el-input
        v-model="filters.keyword"
        clearable
        placeholder="搜索姓名 / 账号"
        style="width: 180px"
      />
      <el-select v-model="filters.preset" placeholder="快捷筛选" clearable style="width: 160px">
        <el-option label="全部学员" value="" />
        <el-option label="次数较少（≤3）" value="low_count" />
        <el-option label="平均分偏低（&lt;60）" value="low_avg" />
        <el-option label="最近得分偏低（&lt;60）" value="low_latest" />
        <el-option label="超时偏多（≥2）" value="timeout" />
        <el-option label="尚未参与面试" value="inactive" />
        <el-option label="尚无考核" value="no_exam" />
      </el-select>
      <span class="filter-label">练习+考核 ≤</span>
      <el-input-number v-model="filters.maxSessions" :min="0" :max="999" controls-position="right" />
      <span class="filter-label">平均分 &lt;</span>
      <el-input-number v-model="filters.maxAvg" :min="0" :max="100" :step="1" controls-position="right" />
      <el-button @click="resetFilters">重置</el-button>
      <span class="filter-count">显示 {{ filteredList.length }} / {{ list.length }} 人</span>
    </div>

    <el-table :data="filteredList" stripe class="students-table" v-loading="loading">
      <el-table-column prop="real_name" label="姓名" width="100" align="center" header-align="center" />
      <el-table-column prop="username" label="账号" width="140" align="center" header-align="center" />
      <el-table-column prop="phone" label="手机号" width="120" align="center" header-align="center" />
      <el-table-column label="目标岗位" min-width="160" align="center" header-align="center">
        <template #default="{ row }">
          {{ (row.target_positions || []).join('、') || row.target_position || '—' }}
        </template>
      </el-table-column>
      <el-table-column prop="practice_count" label="练习" width="70" align="center" header-align="center" />
      <el-table-column prop="exam_count" label="考核" width="70" align="center" header-align="center" />
      <el-table-column label="最近得分" width="90" align="center" header-align="center">
        <template #default="{ row }">{{ fmtScore(row.latest_score) }}</template>
      </el-table-column>
      <el-table-column label="平均分" width="90" align="center" header-align="center">
        <template #default="{ row }">{{ fmtScore(row.avg_score) }}</template>
      </el-table-column>
      <el-table-column label="已评分" width="80" align="center" header-align="center">
        <template #default="{ row }">{{ Number(row.scored_count ?? 0) }}</template>
      </el-table-column>
      <el-table-column label="超时" width="70" align="center" header-align="center">
        <template #default="{ row }">{{ Number(row.timeout_count ?? 0) }}</template>
      </el-table-column>
      <el-table-column prop="latest_interview_at" label="最近面试" width="170" align="center" header-align="center" />
      <el-table-column label="状态" width="80" align="center" header-align="center">
        <template #default="{ row }">{{ row.status === 1 ? '正常' : '禁用' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="240" align="center" header-align="center" fixed="right">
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
        title="账号为「班级名称+姓名拼音首字母」，初始密码为身份证后六位。"
      />
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="create">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="importVisible" title="批量导入学员" width="560px">
      <el-alert
        type="info"
        :closable="false"
        style="margin-bottom: 12px"
        title="请先下载模板填写后上传。账号与密码规则同添加学员。"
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
          <el-table-column prop="row" label="行号" width="70" align="center" />
          <el-table-column prop="real_name" label="姓名" width="100" align="center" />
          <el-table-column prop="reason" label="失败原因" />
        </el-table>
        <el-table
          v-if="importResult.success?.length"
          :data="importResult.success"
          size="small"
          max-height="220"
          style="margin-top: 8px"
        >
          <el-table-column prop="real_name" label="姓名" width="100" align="center" />
          <el-table-column prop="username" label="生成账号" align="center" />
          <el-table-column prop="class_name" label="班级" align="center" />
        </el-table>
      </div>
      <template #footer>
        <el-button @click="importVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api'

const route = useRoute()
const classId = Number(route.params.id)
const list = ref<any[]>([])
const loading = ref(false)
const visible = ref(false)
const saving = ref(false)
const importVisible = ref(false)
const importing = ref(false)
const importResult = ref<any>(null)
const form = reactive({ real_name: '', phone: '', id_card: '' })
const summary = reactive({
  student_count: 0,
  active_interview_students: 0,
  total_sessions: 0,
  avg_score: null as number | null,
  completion_rate: null as number | null,
  timeout_rate: null as number | null,
})

const filters = reactive({
  keyword: '',
  preset: '' as string,
  maxSessions: null as number | null,
  maxAvg: null as number | null,
})

function sessionTotal(row: any) {
  return Number(row.practice_count || 0) + Number(row.exam_count || 0)
}

const filteredList = computed(() => {
  const kw = filters.keyword.trim().toLowerCase()
  return list.value.filter((row) => {
    if (kw) {
      const name = String(row.real_name || '').toLowerCase()
      const user = String(row.username || '').toLowerCase()
      if (!name.includes(kw) && !user.includes(kw)) return false
    }

    const sessions = sessionTotal(row)
    const scored = Number(row.scored_count || 0)
    const avg = row.avg_score == null ? null : Number(row.avg_score)
    const latest = row.latest_score == null ? null : Number(row.latest_score)
    const timeout = Number(row.timeout_count || 0)
    const exam = Number(row.exam_count || 0)

    switch (filters.preset) {
      case 'low_count':
        if (sessions > 3) return false
        break
      case 'low_avg':
        // 无已评分视为偏低关注对象
        if (avg == null || avg >= 60) return false
        break
      case 'low_latest':
        if (latest == null || latest >= 60) return false
        break
      case 'timeout':
        if (timeout < 2) return false
        break
      case 'inactive':
        if (sessions > 0 || scored > 0) return false
        break
      case 'no_exam':
        if (exam > 0) return false
        break
      default:
        break
    }

    if (filters.maxSessions != null && sessions > filters.maxSessions) return false
    if (filters.maxAvg != null) {
      if (avg == null || avg >= filters.maxAvg) return false
    }
    return true
  })
})

function resetFilters() {
  filters.keyword = ''
  filters.preset = ''
  filters.maxSessions = null
  filters.maxAvg = null
}

function fmtScore(v: number | null | undefined) {
  return v == null ? '—' : String(v)
}
function fmtRate(v: number | null | undefined) {
  return v == null ? '—' : `${v}%`
}

const summaryCards = computed(() => [
  {
    label: '参与面试 / 学员',
    value: `${summary.active_interview_students ?? 0}/${summary.student_count ?? 0}`,
    tone: 'tone-a',
  },
  {
    label: '面试总场数',
    value: String(summary.total_sessions ?? 0),
    tone: 'tone-b',
  },
  { label: '班级平均分', value: fmtScore(summary.avg_score), tone: 'tone-c' },
  { label: '正常完成率', value: fmtRate(summary.completion_rate), tone: 'tone-a' },
  { label: '超时率', value: fmtRate(summary.timeout_rate), tone: 'tone-d' },
])

async function load() {
  loading.value = true
  try {
    const res: any = await api.listStudents(classId)
    const data = res.data
    // 兼容旧数组结构
    if (Array.isArray(data)) {
      list.value = data
      Object.assign(summary, {
        student_count: data.length,
        active_interview_students: 0,
        total_sessions: 0,
        avg_score: null,
        completion_rate: null,
        timeout_rate: null,
      })
    } else {
      list.value = data?.students || []
      Object.assign(summary, {
        student_count: 0,
        active_interview_students: 0,
        total_sessions: 0,
        avg_score: null,
        completion_rate: null,
        timeout_rate: null,
        ...(data?.summary || {}),
      })
    }
  } catch (e: any) {
    ElMessage.error(e.message || '加载学员失败')
  } finally {
    loading.value = false
  }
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
    ElMessage.success(`创建成功，账号：${res.data.username}`)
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
  ElMessage.success('密码已重置为身份证后六位')
}
async function toggle(row: any) {
  await api.patchStudent(row.id, { status: row.status === 1 ? 0 : 1 })
  load()
}
onMounted(load)
</script>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}
.actions {
  display: flex;
  gap: 8px;
}
.filter-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin: 0 0 14px;
  padding: 12px 14px;
  background: #f8fafc;
  border: 1px solid #eef2f7;
  border-radius: 10px;
}
.filter-label {
  font-size: 13px;
  color: #64748b;
}
.filter-count {
  margin-left: auto;
  font-size: 13px;
  color: #94a3b8;
}
.import-row {
  display: flex;
  gap: 12px;
  align-items: center;
}
.import-result {
  margin-top: 16px;
}

.stat-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
  margin: 16px 0 18px;
}
.stat {
  border-radius: 12px;
  padding: 14px 16px;
  border: 1px solid #e5e7eb;
  background: #fff;
  text-align: center;
}
.stat-num {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.2;
  color: #111827;
}
.stat-label {
  margin-top: 4px;
  font-size: 12px;
  color: #6b7280;
}
.tone-a .stat-num { color: #0f766e; }
.tone-b .stat-num { color: #1d4f91; }
.tone-c .stat-num { color: #9a6700; }
.tone-d .stat-num { color: #b45309; }

@media (max-width: 1100px) {
  .stat-row {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@media (max-width: 700px) {
  .stat-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
