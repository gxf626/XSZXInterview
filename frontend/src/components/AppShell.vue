<template>
  <el-container class="shell" :class="[`theme-${theme}`, { collapsed }]">
    <el-aside :width="asideWidth" class="aside">
      <div class="brand">
        <span class="brand-mark" />
        <span v-show="!collapsed" class="brand-text">{{ brand }}</span>
      </div>
      <el-menu
        :default-active="activeMenu"
        :collapse="collapsed"
        router
        class="menu"
      >
        <el-menu-item v-for="item in menus" :key="item.path" :index="item.path">
          <el-icon v-if="item.icon"><component :is="item.icon" /></el-icon>
          <template #title>{{ item.title }}</template>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container class="main-wrap">
      <el-header class="header" height="60px">
        <div class="header-left">
          <el-button class="collapse-btn" text @click="collapsed = !collapsed">
            <el-icon :size="18"><Fold v-if="!collapsed" /><Expand v-else /></el-icon>
          </el-button>
          <span class="role-chip">{{ roleLabel }}</span>
        </div>
        <div class="header-right">
          <el-avatar :size="32" class="avatar">{{ avatarText }}</el-avatar>
          <span class="user-name">{{ userName }}</span>
          <el-button type="danger" link @click="onLogout">退出</el-button>
        </div>
      </el-header>
      <el-main class="main">
        <div class="main-inner fade-up">
          <router-view />
        </div>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Expand, Fold } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'

export type ShellMenuItem = {
  path: string
  title: string
  icon?: string
}

const props = defineProps<{
  brand: string
  roleLabel: string
  theme: 'student' | 'teacher' | 'admin'
  menus: ShellMenuItem[]
}>()

const route = useRoute()
const router = useRouter()
const store = useUserStore()
const collapsed = ref(false)

const asideWidth = computed(() => (collapsed.value ? '64px' : '220px'))

const userName = computed(() => store.user?.real_name || store.user?.username || '用户')
const avatarText = computed(() => String(userName.value).slice(0, 1))

const activeMenu = computed(() => {
  const path = route.path

  // 面试中 / 报告页：高亮更贴近用户心智的菜单项
  if (/\/interview\/\d+\/report/.test(path)) {
    const hist = props.menus.find((m) => m.path.includes('/history'))
    if (hist) return hist.path
  }
  if (/\/interview\/\d+/.test(path)) {
    const neu = props.menus.find((m) => m.path.includes('/interview/new'))
    if (neu) return neu.path
  }
  if (/\/classes\/\d+/.test(path)) {
    const cls = props.menus.find((m) => m.path.includes('/classes'))
    if (cls) return cls.path
  }

  const sorted = [...props.menus].sort((a, b) => b.path.length - a.path.length)
  const hit = sorted.find((m) => path === m.path || path.startsWith(m.path + '/'))
  return hit?.path || path
})

function syncMobile() {
  if (window.innerWidth < 768) collapsed.value = true
}

function onLogout() {
  store.logout()
  router.push('/login')
}

onMounted(() => {
  syncMobile()
  window.addEventListener('resize', syncMobile)
})

onUnmounted(() => {
  window.removeEventListener('resize', syncMobile)
})

watch(
  () => route.path,
  () => {
    if (window.innerWidth < 768) collapsed.value = true
  },
)
</script>

<style scoped>
.shell {
  min-height: 100vh;
  background: var(--bg);
}

.aside {
  display: flex;
  flex-direction: column;
  transition: width 0.2s ease;
  overflow: hidden;
  border-right: 1px solid transparent;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 60px;
  padding: 0 18px;
  font-weight: 700;
  font-size: 17px;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.brand-mark {
  width: 10px;
  height: 10px;
  border-radius: 3px;
  flex-shrink: 0;
  box-shadow: 0 0 0 3px rgba(255, 255, 255, 0.15);
}

.brand-text {
  overflow: hidden;
  text-overflow: ellipsis;
}

.menu {
  border-right: none !important;
  background: transparent !important;
  flex: 1;
  padding: 8px;
}

.menu :deep(.el-menu-item) {
  border-radius: 10px;
  margin-bottom: 4px;
  height: 44px;
  transition: background 0.2s ease, color 0.2s ease;
}

.main-wrap {
  min-width: 0;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
}

.header-left,
.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.collapse-btn {
  padding: 8px;
}

.role-chip {
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}

.avatar {
  background: linear-gradient(135deg, #60a5fa, #2563eb);
  color: #fff;
  font-size: 14px;
  font-weight: 600;
}

.user-name {
  color: var(--text);
  font-size: 14px;
  font-weight: 500;
}

.main {
  padding: 20px;
  background:
    radial-gradient(1200px 400px at 10% -10%, rgba(37, 99, 235, 0.06), transparent 60%),
    var(--bg);
}

.main-inner {
  max-width: 1200px;
  margin: 0 auto;
}

/* Theme: student */
.theme-student .aside {
  background: linear-gradient(180deg, #0f172a 0%, #111827 100%);
  color: #fff;
}
.theme-student .brand-mark {
  background: #38bdf8;
}
.theme-student .menu :deep(.el-menu-item) {
  color: #cbd5e1;
}
.theme-student .menu :deep(.el-menu-item:hover) {
  background: rgba(255, 255, 255, 0.06);
  color: #fff;
}
.theme-student .menu :deep(.el-menu-item.is-active) {
  background: rgba(56, 189, 248, 0.16);
  color: #fff;
}

/* Theme: teacher */
.theme-teacher .aside {
  background: linear-gradient(180deg, #0f766e 0%, #115e59 100%);
  color: #fff;
}
.theme-teacher .brand-mark {
  background: #5eead4;
}
.theme-teacher .menu :deep(.el-menu-item) {
  color: #ccfbf1;
}
.theme-teacher .menu :deep(.el-menu-item:hover) {
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
}
.theme-teacher .menu :deep(.el-menu-item.is-active) {
  background: rgba(255, 255, 255, 0.14);
  color: #fff;
}
.theme-teacher .role-chip {
  background: #ecfdf5;
  color: #0f766e;
}

/* Theme: admin */
.theme-admin .aside {
  background: linear-gradient(180deg, #1e3a8a 0%, #1e40af 100%);
  color: #fff;
}
.theme-admin .brand-mark {
  background: #93c5fd;
}
.theme-admin .menu :deep(.el-menu-item) {
  color: #bfdbfe;
}
.theme-admin .menu :deep(.el-menu-item:hover) {
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
}
.theme-admin .menu :deep(.el-menu-item.is-active) {
  background: rgba(255, 255, 255, 0.16);
  color: #fff;
}
.theme-admin .role-chip {
  background: #eff6ff;
  color: #1d4ed8;
}

@media (max-width: 768px) {
  .main {
    padding: 12px;
  }
  .user-name {
    display: none;
  }
  .header {
    padding: 0 12px;
  }
}
</style>
