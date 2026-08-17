<template>
  <el-container class="layout">
    <el-aside width="220px" class="aside">
      <div class="brand">讲师工作台</div>
      <el-menu :default-active="route.path" router>
        <el-menu-item index="/teacher">首页</el-menu-item>
        <el-menu-item index="/teacher/classes">我的班级</el-menu-item>
        <el-menu-item index="/teacher/resume-templates">优秀简历模版</el-menu-item>
      </el-menu>
    </el-aside>
    <el-container class="main-wrap">
      <el-header class="header">
        <span>{{ store.user?.real_name }}（讲师）</span>
        <el-button link type="danger" @click="onLogout">退出</el-button>
      </el-header>
      <el-main><router-view /></el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
const route = useRoute()
const router = useRouter()
const store = useUserStore()
function onLogout() {
  store.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout {
  min-height: 100vh;
}
.aside {
  position: fixed;
  left: 0;
  top: 0;
  bottom: 0;
  z-index: 100;
  overflow-y: auto;
  background: #0f766e;
  color: #fff;
}
.main-wrap {
  margin-left: 220px;
  min-width: 0;
  flex: 1;
}
.brand {
  padding: 20px 16px;
  font-weight: 700;
  font-size: 18px;
}
.aside :deep(.el-menu) {
  border-right: none;
  background: transparent;
}
.aside :deep(.el-menu-item) {
  color: #ccfbf1;
}
.aside :deep(.el-menu-item.is-active) {
  background: #115e59;
  color: #fff;
}
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #fff;
  border-bottom: 1px solid #e5e7eb;
}
</style>
