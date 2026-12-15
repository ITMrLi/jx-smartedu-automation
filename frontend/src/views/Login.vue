<template>
  <div class="login-page">
    <span class="blob blob-1" />
    <span class="blob blob-2" />
    <span class="blob blob-3" />

    <div class="login-card">
      <div class="login-head">
        <div class="login-logo">
          <el-icon :size="26"><Cpu /></el-icon>
        </div>
        <h1 class="login-title">学习订单</h1>
        <p class="login-sub">江西智慧教育平台 · 订单管理系统</p>
      </div>

      <el-form ref="formRef" :model="form" :rules="rules" label-width="0" class="login-form">
        <el-form-item prop="username">
          <el-input
            v-model="form.username"
            placeholder="管理员用户名"
            :prefix-icon="User"
            size="large"
            @keyup.enter="handleLogin"
          />
        </el-form-item>
        <el-form-item prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="管理员密码"
            :prefix-icon="Lock"
            size="large"
            show-password
            @keyup.enter="handleLogin"
          />
        </el-form-item>
        <el-form-item>
          <el-button
            type="primary"
            size="large"
            :loading="loading"
            class="login-btn"
            @click="handleLogin"
          >
            {{ loading ? '登录中...' : '登 录' }}
          </el-button>
        </el-form-item>
      </el-form>

      <div class="login-hint">默认账号 admin / admin123</div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock, Cpu } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()
const loading = ref(false)
const formRef = ref(null)

const form = reactive({ username: '', password: '' })

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

const handleLogin = async () => {
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  loading.value = true
  try {
    await authStore.login(form.username, form.password)
    ElMessage.success('登录成功')
    router.push('/')
  } catch {}
  finally { loading.value = false }
}
</script>

<style scoped>
.login-page {
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #1b1e2b;
  position: relative;
  overflow: hidden;
}

.blob {
  position: absolute;
  border-radius: 50%;
  filter: blur(60px);
  opacity: .5;
}
.blob-1 { width: 340px; height: 340px; background: #4f5bd5; top: -80px; left: -60px; animation: floatBlob 11s var(--ease) infinite; }
.blob-2 { width: 300px; height: 300px; background: #2f3563; bottom: -70px; right: -40px; animation: floatBlob 13s var(--ease) infinite reverse; }
.blob-3 { width: 220px; height: 220px; background: #3b4290; top: 40%; right: 18%; animation: floatBlob 15s var(--ease) infinite; }

.login-card {
  position: relative;
  z-index: 1;
  width: 400px;
  background: var(--surface);
  border-radius: 18px;
  padding: 40px 36px 30px;
  box-shadow: 0 24px 60px rgba(0, 0, 0, .35);
  animation: popIn .45s var(--ease) both;
}

.login-head { text-align: center; margin-bottom: 26px; }
.login-logo {
  width: 56px; height: 56px; margin: 0 auto 14px;
  border-radius: 16px; background: var(--brand); color: #fff;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 10px 24px rgba(79, 91, 213, .4);
}
.login-title { margin: 0; font-size: 26px; font-weight: 700; letter-spacing: 1px; color: var(--ink); }
.login-sub { margin: 4px 0 0; font-size: 13px; color: var(--muted); }

.login-form { margin-top: 4px; }
.login-btn { width: 100%; height: 46px; font-size: 16px; font-weight: 600; letter-spacing: 4px; border-radius: 10px; }
.login-hint { text-align: center; color: var(--muted); font-size: 12px; margin-top: 6px; }
</style>
