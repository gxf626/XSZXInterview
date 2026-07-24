<template>
  <div class="login-wrap">
    <div class="login-card">
      <h1>智能面试官系统</h1>
      <p class="sub">培训机构模拟面试平台</p>
      <el-form :model="form" @submit.prevent>
        <el-form-item label="账号">
          <el-input v-model="form.username" placeholder="手机号 / 用户名" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" show-password placeholder="请输入密码" />
        </el-form-item>
        <el-button type="primary" style="width:100%" :loading="loading" @click="onLogin">登录</el-button>
      </el-form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/stores/user'

const store = useUserStore()
const router = useRouter()
const loading = ref(false)
const form = reactive({ username: '', password: '' })

async function onLogin() {
  if (!form.username || !form.password) {
    ElMessage.warning('请输入账号和密码')
    return
  }
  loading.value = true
  try {
    const data = await store.login(form.username.trim(), form.password)
    ElMessage.success('登录成功')
    if (data.must_change_password) {
      router.push('/change-password')
      return
    }
    const role = data.user.role
    if (role === 'admin') router.push('/admin/users')
    else if (role === 'teacher') router.push('/teacher')
    else router.push('/student')
  } catch (e: any) {
    ElMessage.error(e.message || '登录失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-wrap {
  min-height: 100vh;
  display: grid;
  place-items: center;
  background: linear-gradient(145deg, #e8eef9, #f7fafc 45%, #e6f4f1);
}
.login-card {
  width: 400px;
  background: #fff;
  border-radius: 16px;
  padding: 32px;
  box-shadow: 0 10px 30px rgba(15, 23, 42, .08);
}
h1 { margin: 0; font-size: 24px; }
.sub { margin: 8px 0 24px; color: #6b7280; }
</style>
