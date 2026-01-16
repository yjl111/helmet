<template>
  <div class="page">
    <el-card class="card" shadow="hover">
      <div class="card-head">
        <div class="dot" />
        <div>
          <div class="h1">注册</div>
          <div class="sub">创建一个新账号并自动登录</div>
        </div>
      </div>

      <el-form :model="form" label-position="top">
        <el-form-item label="用户名">
          <el-input v-model="form.username" placeholder="请输入用户名" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" show-password placeholder="请输入密码" />
        </el-form-item>
        <el-form-item label="确认密码">
          <el-input v-model="form.password2" type="password" show-password placeholder="请再次输入密码" />
        </el-form-item>

        <el-button type="primary" style="width:100%" :loading="loading" @click="doRegister">
          注册并进入系统
        </el-button>

        <div class="foot">
          已有账号？
          <el-link type="primary" :underline="false" @click="router.push('/login')">去登录</el-link>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '../api/http'

const router = useRouter()
const loading = ref(false)
const form = ref({ username: '', password: '', password2: '' })

async function doRegister() {
  if (!form.value.username || !form.value.password) return ElMessage.warning('请输入用户名和密码')
  if (form.value.password.length < 4) return ElMessage.warning('密码长度建议 ≥ 4')
  if (form.value.password !== form.value.password2) return ElMessage.error('两次输入的密码不一致')

  loading.value = true
  try {
    const res = await http.post('/auth/register', {
      username: form.value.username,
      password: form.value.password,
    })

    // 后端会返回 token（没有也不影响：给你留兼容）
    const token = res?.data?.access_token
    if (token) {
      localStorage.setItem('token', token)
      localStorage.setItem('username', res?.data?.username || form.value.username)
      localStorage.setItem('role', res?.data?.role || 'user')
      ElMessage.success('注册成功，已自动登录')
      router.push('/detect')
    } else {
      ElMessage.success('注册成功，请登录')
      router.push('/login')
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '注册失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background: linear-gradient(135deg, #0f172a 0%, #111827 45%, #0b1220 100%);
  padding: 24px;
}

.card {
  width: 380px;
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.card-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
  background: #67c23a;
  box-shadow: 0 0 0 6px rgba(103, 194, 58, 0.15);
}

.h1 {
  font-size: 20px;
  font-weight: 700;
}

.sub {
  color: #6b7280;
  font-size: 12px;
}

.foot {
  margin-top: 12px;
  color: #6b7280;
  font-size: 13px;
  text-align: center;
}
</style>
