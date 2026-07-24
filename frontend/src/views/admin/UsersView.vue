<template>
  <div class="page-card">
    <div class="head">
      <h2 class="page-title">用户管理</h2>
      <el-button type="primary" @click="visible=true">创建讲师</el-button>
    </div>
    <el-form inline>
      <el-form-item label="角色">
        <el-select v-model="query.role" clearable style="width:140px">
          <el-option label="管理员" value="admin" />
          <el-option label="讲师" value="teacher" />
          <el-option label="学员" value="student" />
        </el-select>
      </el-form-item>
      <el-form-item label="关键词"><el-input v-model="query.keyword" clearable /></el-form-item>
      <el-button @click="load">查询</el-button>
    </el-form>
    <el-table :data="items" stripe>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="username" label="用户名" />
      <el-table-column prop="real_name" label="姓名" />
      <el-table-column prop="role" label="角色" width="100" />
      <el-table-column prop="phone" label="手机号" width="140" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">{{ row.status === 1 ? '正常' : '禁用' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="140">
        <template #default="{ row }">
          <el-button v-if="row.role !== 'admin'" link type="danger" @click="toggle(row)">
            {{ row.status === 1 ? '禁用' : '启用' }}
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="visible" title="创建讲师" width="520px">
      <el-form label-width="100px">
        <el-form-item label="用户名">
          <el-input v-model="form.username" placeholder="格式：xszx讲师名字_编号，如 xszx张三_01" />
        </el-form-item>
        <el-form-item label="姓名"><el-input v-model="form.real_name" /></el-form-item>
        <el-form-item label="手机号"><el-input v-model="form.phone" /></el-form-item>
      </el-form>
      <el-alert type="info" :closable="false" title="讲师初始密码统一为 xszx，首次登录必须修改密码。" />
      <template #footer>
        <el-button @click="visible=false">取消</el-button>
        <el-button type="primary" @click="create">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'

const items = ref<any[]>([])
const visible = ref(false)
const query = reactive({ role: '', keyword: '' })
const form = reactive({ username: '', real_name: '', phone: '' })

async function load() {
  const res: any = await api.listUsers({ ...query })
  items.value = res.data.items || []
}
async function create() {
  if (!form.username || !form.real_name) return ElMessage.warning('请填写用户名和姓名')
  await api.createTeacher({ ...form })
  ElMessage.success('讲师创建成功，初始密码为 xszx')
  visible.value = false
  form.username = form.real_name = form.phone = ''
  load()
}
async function toggle(row: any) {
  await api.patchUser(row.id, { status: row.status === 1 ? 0 : 1 })
  load()
}
onMounted(load)
</script>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: center; }
</style>
