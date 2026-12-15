<template>
  <el-container class="app-shell">
    <!-- 侧边栏（深色纯底） -->
    <el-aside width="232px" class="side">
      <div class="side-brand">
        <div class="side-logo">
          <el-icon :size="20"><Cpu /></el-icon>
        </div>
        <div class="side-brand-text">
          <div class="side-brand-title">学习订单</div>
          <div class="side-brand-sub">订单管理系统</div>
        </div>
      </div>

      <el-menu
        :default-active="activeMenu"
        router
        class="side-menu"
        background-color="transparent"
        text-color="var(--side-text)"
        active-text-color="var(--side-active-text)"
      >
        <el-menu-item index="/orders/new">
          <el-icon><Plus /></el-icon>
          <span>新建订单</span>
        </el-menu-item>
        <el-menu-item index="/orders">
          <el-icon><List /></el-icon>
          <span>订单管理</span>
        </el-menu-item>
        <el-menu-item index="/config">
          <el-icon><Setting /></el-icon>
          <span>系统配置</span>
        </el-menu-item>
      </el-menu>

      <div class="side-foot">
        <span class="side-dot" />
        服务运行中
      </div>
    </el-aside>

    <el-container>
      <!-- 顶栏 -->
      <el-header class="topbar">
        <div class="topbar-title">{{ pageTitle }}</div>
        <div class="topbar-right">
          <div class="topbar-user">
            <el-icon><UserFilled /></el-icon>
            <span>管理员</span>
          </div>
          <el-button text class="topbar-logout" @click="handleLogout">
            <el-icon><SwitchButton /></el-icon>
            退出
          </el-button>
        </div>
      </el-header>

      <!-- 主内容区 -->
      <el-main class="main">
        <router-view v-slot="{ Component }">
          <transition name="route-fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { UserFilled, Plus, List, Setting, Cpu, SwitchButton } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const activeMenu = computed(() => {
  const path = route.path
  if (path.startsWith('/orders/new')) return '/orders/new'
  if (path.startsWith('/orders') && path !== '/orders') return '/orders'
  if (path.startsWith('/config')) return '/config'
  return path
})

const titleMap = {
  '/orders/new': '新建订单',
  '/orders': '订单管理',
  '/config': '系统配置',
}
const pageTitle = computed(() => {
  if (route.path.startsWith('/orders/new')) return '新建订单'
  if (route.path.startsWith('/orders') && route.path !== '/orders') return '订单详情'
  return titleMap[route.path] || '订单管理'
})

const handleLogout = () => {
  authStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.app-shell { height: 100vh; }

.side {
  background: var(--side-bg);
  display: flex;
  flex-direction: column;
  border-right: none;
}

.side-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 20px 20px 18px;
  animation: fadeIn .5s var(--ease) both;
}
.side-logo {
  width: 38px; height: 38px; border-radius: 10px;
  background: var(--brand); color: #fff;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 4px 12px rgba(79, 91, 213, .4);
  flex-shrink: 0;
}
.side-brand-title { color: #fff; font-size: 17px; font-weight: 700; letter-spacing: .5px; line-height: 1.2; }
.side-brand-sub { color: var(--side-text-dim); font-size: 12px; margin-top: 2px; }

.side-menu { flex: 1; border-right: none; padding: 8px 12px; }
.side-menu :deep(.el-menu-item) {
  height: 46px; line-height: 46px; border-radius: 9px; margin-bottom: 4px;
  font-size: 14px;
  transition: background-color var(--dur) var(--ease), color var(--dur) var(--ease),
              transform var(--dur) var(--ease);
}
.side-menu :deep(.el-menu-item:hover) {
  background: var(--side-hover); color: #fff; transform: translateX(2px);
}
.side-menu :deep(.el-menu-item.is-active) {
  background: var(--brand); color: #fff; font-weight: 600;
  box-shadow: 0 4px 12px rgba(79, 91, 213, .35);
}
.side-menu :deep(.el-menu-item.is-active:hover) { background: var(--brand-hover); transform: none; }

.side-foot {
  padding: 14px 22px; color: var(--side-text-dim); font-size: 12px;
  display: flex; align-items: center; gap: 8px;
  border-top: 1px solid rgba(255, 255, 255, .06);
}
.side-dot {
  width: 8px; height: 8px; border-radius: 50%; background: #4ade80;
  box-shadow: 0 0 0 3px rgba(74, 222, 128, .18);
  animation: pulse 1.8s infinite;
}

.topbar {
  height: 60px; background: var(--surface);
  border-bottom: 1px solid var(--border);
  display: flex; align-items: center; padding: 0 28px;
}
.topbar-title { font-size: 17px; font-weight: 600; color: var(--ink); }
.topbar-right { margin-left: auto; display: flex; align-items: center; gap: 14px; }
.topbar-user {
  display: flex; align-items: center; gap: 7px;
  font-size: 14px; color: var(--ink-2);
  padding: 6px 12px; border-radius: 20px; background: var(--brand-soft);
}
.topbar-logout { color: var(--muted); }
.topbar-logout:hover { color: var(--brand); }

.main { background: var(--app-bg); padding: 24px 28px; }
</style>
