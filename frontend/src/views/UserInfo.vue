<template>
  <el-card class="wrap" shadow="hover">
    <div class="head">
      <div>
        <div class="h1">用户信息</div>
        <div class="sub">当前登录账号详情</div>
      </div>
      <el-button type="danger" plain @click="logout">退出登录</el-button>
    </div>

    <el-divider />

    <el-descriptions v-if="loading === false" :column="1" border>
      <el-descriptions-item label="用户ID">{{ user.id ?? '-' }}</el-descriptions-item>
      <el-descriptions-item label="用户名">{{ user.username ?? '-' }}</el-descriptions-item>
      <el-descriptions-item label="角色">{{ user.role ?? '-' }}</el-descriptions-item>
    </el-descriptions>

    <el-skeleton v-if="loading" :rows="4" animated />

    <el-alert
      v-if="error"
      title="获取用户信息失败"
      type="error"
      :description="error"
      show-icon
      class="mt"
    />
  </el-card>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '../api/http'

const loading = ref(true)
const error = ref('')
const user = ref({})

async function fetchMe() {
  loading.value = true
  error.value = ''
  try {
    const res = await http.get('/user/me')
    user.value = res.data
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || '未知错误'
  } finally {
    loading.value = false
  }
}

function logout() {
  localStorage.removeItem('token')
  localStorage.removeItem('username')
  ElMessage.success('已退出登录')
  window.location.href = '/login'
}

onMounted(fetchMe)
</script>

<style scoped>
.wrap { max-width: 720px; margin: 20px auto; border-radius: 14px; }
.head { display: flex; justify-content: space-between; align-items: center; }
.h1 { font-size: 20px; font-weight: 800; }
.sub { color: #64748b; margin-top: 4px; }
.mt { margin-top: 16px; }
</style>
