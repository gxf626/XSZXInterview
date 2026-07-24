<template>
  <div class="page-card">
    <div class="head">
      <h2 class="page-title">班级管理</h2>
      <el-button type="primary" @click="openCreate">新建班级</el-button>
    </div>
    <el-table :data="list" stripe>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column prop="code" label="班级编号" width="120" />
      <el-table-column prop="name" label="班级名称" />
      <el-table-column prop="teacher_name" label="负责讲师" width="120" />
      <el-table-column prop="student_count" label="学员数" width="90" />
      <el-table-column prop="started_on" label="开班日期" width="120" />
      <el-table-column label="操作" width="120">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑/改派</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="visible" :title="editing ? '编辑班级' : '新建班级'" width="520px">
      <el-form label-width="100px">
        <el-form-item label="班级名称" required>
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="班级编号">
          <el-input v-model="form.code" placeholder="选填，如 Java2401" />
        </el-form-item>
        <el-form-item label="负责讲师" required>
          <el-select v-model="form.teacher_id" filterable style="width: 100%" placeholder="请选择讲师">
            <el-option
              v-for="t in teachers"
              :key="t.id"
              :label="`${t.real_name}（${t.username}）`"
              :value="t.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="开班日期">
          <el-date-picker v-model="form.started_on" type="date" value-format="YYYY-MM-DD" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="visible=false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'

const list = ref<any[]>([])
const teachers = ref<any[]>([])
const visible = ref(false)
const editing = ref(false)
const editingId = ref<number | null>(null)
const saving = ref(false)
const form = reactive({
  name: '',
  code: '',
  teacher_id: undefined as number | undefined,
  started_on: '',
  remark: '',
})

async function load() {
  const [cr, ur]: any[] = await Promise.all([
    api.adminListClasses(),
    api.listUsers({ role: 'teacher', page_size: 100 }),
  ])
  list.value = cr.data || []
  teachers.value = (ur.data.items || []).filter((u: any) => u.status === 1)
}

function openCreate() {
  editing.value = false
  editingId.value = null
  form.name = ''
  form.code = ''
  form.teacher_id = undefined
  form.started_on = ''
  form.remark = ''
  visible.value = true
}

function openEdit(row: any) {
  editing.value = true
  editingId.value = row.id
  form.name = row.name
  form.code = row.code || ''
  form.teacher_id = row.teacher_id
  form.started_on = row.started_on || ''
  form.remark = row.remark || ''
  visible.value = true
}

async function save() {
  if (!form.name.trim()) return ElMessage.warning('请填写班级名称')
  if (!form.teacher_id) return ElMessage.warning('请选择负责讲师')
  saving.value = true
  try {
    const payload = {
      name: form.name.trim(),
      code: form.code.trim() || undefined,
      teacher_id: form.teacher_id,
      started_on: form.started_on || undefined,
      remark: form.remark || undefined,
    }
    if (editing.value && editingId.value) {
      await api.adminUpdateClass(editingId.value, payload)
      ElMessage.success('已更新')
    } else {
      await api.adminCreateClass(payload)
      ElMessage.success('班级已创建并分配给讲师')
    }
    visible.value = false
    load()
  } catch (e: any) {
    ElMessage.error(e.message || '保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: center; }
</style>
