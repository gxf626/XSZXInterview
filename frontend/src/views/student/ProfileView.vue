<template>
  <div class="page-card">
    <h2 class="page-title">个人资料</h2>
    <el-form label-width="110px" style="max-width: 640px" v-loading="loading">
      <el-form-item label="账号">
        <span>{{ form.username }}</span>
      </el-form-item>
      <el-form-item label="姓名">
        <el-input v-model="form.real_name" maxlength="64" />
      </el-form-item>
      <el-form-item label="手机号">
        <span>{{ form.phone || '—' }}</span>
      </el-form-item>
      <el-form-item label="目标岗位" required>
        <div class="pos-list">
          <div v-for="(p, idx) in form.target_positions" :key="idx" class="pos-row">
            <el-input
              v-model="form.target_positions[idx]"
              maxlength="64"
              placeholder="如：Java后端开发工程师"
            />
            <el-button
              v-if="form.target_positions.length > 1"
              link
              type="danger"
              @click="removePos(idx)"
            >
              删除
            </el-button>
          </div>
          <el-button
            v-if="form.target_positions.length < 3"
            link
            type="primary"
            @click="addPos"
          >
            + 添加岗位（还可加 {{ 3 - form.target_positions.length }} 个）
          </el-button>
          <div class="tip">请填写 1～3 个意向岗位，开始面试时可直接选用。</div>
        </div>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </el-form-item>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import { useUserStore } from '@/stores/user'

const store = useUserStore()
const loading = ref(false)
const saving = ref(false)
const form = reactive({
  username: '',
  real_name: '',
  phone: '',
  target_positions: [''] as string[],
})

function addPos() {
  if (form.target_positions.length >= 3) return
  form.target_positions.push('')
}

function removePos(idx: number) {
  form.target_positions.splice(idx, 1)
  if (!form.target_positions.length) form.target_positions.push('')
}

async function load() {
  loading.value = true
  try {
    const data = await store.fetchMe()
    form.username = data.username
    form.real_name = data.real_name
    form.phone = data.phone || ''
    const list = [...(data.target_positions || [])]
    form.target_positions = list.length ? list : ['']
  } finally {
    loading.value = false
  }
}

async function save() {
  if (!form.real_name.trim()) return ElMessage.warning('请填写姓名')
  const positions = form.target_positions.map((s) => s.trim()).filter(Boolean)
  if (!positions.length) return ElMessage.warning('请至少填写 1 个目标岗位')
  if (positions.length > 3) return ElMessage.warning('目标岗位最多 3 个')
  saving.value = true
  try {
    await api.updateMe({
      real_name: form.real_name.trim(),
      target_positions: positions,
    })
    const data = await store.fetchMe()
    form.target_positions = data.target_positions?.length ? [...data.target_positions] : ['']
    ElMessage.success('已保存')
  } catch (e: any) {
    ElMessage.error(e.message || '保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.pos-list { width: 100%; }
.pos-row { display: flex; gap: 8px; align-items: center; margin-bottom: 8px; }
.tip { color: #6b7280; font-size: 12px; margin-top: 6px; line-height: 1.5; }
</style>
