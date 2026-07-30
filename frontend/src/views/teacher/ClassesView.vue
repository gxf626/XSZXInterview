<template>
  <div class="page-card">
    <div class="head">
      <h2 class="page-title">我的班级</h2>
    </div>
    <el-table :data="list" stripe>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="code" label="班级编号" width="140" />
      <el-table-column prop="name" label="班级名称" />
      <el-table-column prop="student_count" label="学员数" width="100" />
      <el-table-column prop="started_on" label="开班日期" width="140" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">{{ row.status === 1 ? '实训中' : '已结训' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
          <el-button link type="primary" @click="$router.push(`/teacher/classes/${row.id}/students`)">
            学员管理
          </el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '@/api'

const list = ref<any[]>([])

async function load() {
  const res: any = await api.listClasses()
  list.value = res.data || []
}
onMounted(load)
</script>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: center; }
</style>
