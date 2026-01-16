<template>
  <div class="page">
    <el-card class="card" shadow="hover">
      <div class="card-head">
        <div class="dot" />
        <div>
          <div class="h1">登录</div>
          <div class="sub">使用你的账号进入系统</div>
        </div>
      </div>

      <el-form :model="form" label-position="top" @keyup.enter="doLogin">
        <el-form-item label="用户名">
          <el-input v-model.trim="form.username" placeholder="请输入用户名" />
        </el-form-item>

        <el-form-item label="密码">
          <el-input v-model.trim="form.password" type="password" show-password placeholder="请输入密码" />
        </el-form-item>

        <el-button type="primary" class="btn" :loading="loading" @click="doLogin">
          登录
        </el-button>

        <div class="foot">
          <span>还没有账号？</span>
          <el-button link type="primary" @click="goRegister">去注册</el-button>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '../api/http'

const router = useRouter()
const loading = ref(false)

const form = reactive({
  username: '',
  password: '',
})

function goRegister() {
  router.push('/register')
}

async function doLogin() {
  if (!form.username || !form.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }

  loading.value = true
  try {
    const res = await http.post('/auth/login', { username: form.username, password: form.password })
    const token = res?.data?.access_token
    if (!token) throw new Error('no token')

    localStorage.setItem('token', token)
    localStorage.setItem('username', form.username)

    ElMessage.success('登录成功')
    router.replace('/detect')
  } catch (e) {
    ElMessage.error('登录失败：用户名或密码错误')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: radial-gradient(1200px 500px at 10% 10%, #e0f2fe 0%, transparent 55%),
    radial-gradient(1200px 500px at 90% 20%, #ede9fe 0%, transparent 55%),
    #f6f8fb;
}

.card {
  width: 380px;
  border-radius: 14px;
}

.card-head {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 12px;
}

.dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #409eff;
  box-shadow: 0 0 0 6px rgba(64, 158, 255, 0.15);
}

.h1 {
  font-size: 18px;
  font-weight: 700;
  line-height: 1.2;
}

.sub {
  font-size: 12px;
  color: #64748b;
  margin-top: 4px;
}

.btn {
  width: 100%;
  margin-top: 4px;
  border-radius: 10px;
}

.foot {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
  color: #64748b;
  font-size: 13px;
}
</style>
