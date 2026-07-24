<template>
  <div class="wrap">
    <div class="card">
      <h2>修改密码</h2>
      <p>首次登录或重置后，请先修改密码再使用系统功能。</p>
      <el-form label-width="90px">
        <el-form-item label="原密码">
          <el-input v-model="form.old_password" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="form.new_password" type="password" show-password />
        </el-form-item>
        <el-form-item label="确认密码">
          <el-input v-model="form.confirm" type="password" show-password />
        </el-form-item>
        <el-button type="primary" :loading="loading" @click="submit">确认修改</el-button>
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
const form = reactive({ old_password: '', new_password: '', confirm: '' })

async function submit() {
  if (!form.old_password || !form.new_password) {
    ElMessage.warning('请填写完整')
    return
  }
  if (form.new_password !== form.confirm) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }
  loading.value = true
  try {
    await store.changePassword(form.old_password, form.new_password)
    ElMessage.success('修改成功')
    const role = store.user?.role
    if (role === 'admin') router.push('/admin/users')
    else if (role === 'teacher') router.push('/teacher')
    else router.push('/student')
  } catch (e: any) {
    ElMessage.error(e.message || '修改失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.wrap { min-height: 100vh; display: grid; place-items: center; }
.card { width: 460px; background: #fff; border-radius: 12px; padding: 28px; }
</style>
