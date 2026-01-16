<template>
  <!-- 登录/注册页：不显示侧边栏和顶部栏 -->
  <div v-if="isAuthPage" class="auth-shell">
    <router-view />
  </div>

  <!-- 业务页：显示完整布局 -->
  <el-container v-else class="layout">
    <el-header class="header">
      <div class="brand" @click="goHome">
        <div class="logo-dot" />
        <span class="title">安全帽 / 反光衣佩戴检测系统</span>
      </div>

      <div class="header-right">
        <el-tooltip content="用户信息" placement="bottom">
          <el-button class="user-btn" link @click="goUser">
            <el-tag type="success" effect="dark">{{ displayName }}</el-tag>
          </el-button>
        </el-tooltip>

        <el-button type="danger" plain size="small" @click="logout">退出</el-button>
      </div>
    </el-header>

    <el-container>
      <el-aside width="220px" class="aside">
        <el-menu
          router
          :default-active="route.path"
          background-color="#001529"
          text-color="#fff"
          active-text-color="#409EFF"
        >
          <el-menu-item index="/train">模型训练</el-menu-item>
          <el-menu-item index="/detect">实时检测</el-menu-item>
          <el-menu-item index="/stat">数据统计</el-menu-item>
          <el-menu-item index="/user">用户信息</el-menu-item>
        </el-menu>
      </el-aside>

      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'

const router = useRouter()
const route = useRoute()

const isAuthPage = computed(() => route.path === '/login' || route.path === '/register')

const displayName = computed(() => {
  return localStorage.getItem('username') || '管理员'
})

function goHome() {
  router.push('/detect')
}

function goUser() {
  router.push('/user')
}

function logout() {
  localStorage.removeItem('token')
  localStorage.removeItem('username')
  router.push('/login')
}
</script>

<style scoped>
.auth-shell {
  min-height: 100vh;
  background: radial-gradient(1200px circle at 20% 10%, rgba(64, 158, 255, 0.18), transparent 40%),
    radial-gradient(1000px circle at 80% 30%, rgba(22, 163, 74, 0.12), transparent 40%),
    #f5f7fa;
  display: flex;
  align-items: flex-start;
}

.layout {
  height: 100vh;
}

.header {
  background: #0f172a;
  color: #fff;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 20px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
}

.logo-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #409eff;
  box-shadow: 0 0 0 4px rgba(64, 158, 255, 0.22);
}

.title {
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.3px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.user-btn {
  padding: 0;
}

.aside {
  background: #001529;
}

.main {
  background: #f5f7fa;
  padding: 20px;
}
</style>
