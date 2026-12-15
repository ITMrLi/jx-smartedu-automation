<template>
  <el-card class="page-anim">
    <template #header>
      <h3 style="font-size: 18px; margin: 0; font-weight: 600; display: flex; align-items: center; gap: 8px; color: var(--ink)">
        <el-icon color="var(--brand)"><Plus /></el-icon>
        新建学习订单
      </h3>
    </template>

    <el-form :model="config" label-width="100px">
      <el-form-item label="任务类型" size="large">
        <el-select v-model="config.task_type" style="width: 340px" placeholder="请选择任务类型">
          <el-option label="📚 全自动（检测学时+自动补选+刷完全部课程）" value="full" />
        </el-select>
      </el-form-item>
      <el-form-item label="账号密码" size="large">
        <el-input v-model="accountInput" placeholder="账号 空格 密码，如 13812345678 password123" clearable style="width: 380px">
          <template #prefix><el-icon><Key /></el-icon></template>
        </el-input>
      </el-form-item>
      <el-form-item label=" " label-width="100px" style="margin-bottom: 8px">
        <div style="display: flex; gap: 14px">
          <el-button type="primary" round size="large" :loading="verifying" style="min-width: 120px" @click="handleVerify">
            <el-icon><Search /></el-icon> 立即查询
          </el-button>
          <el-button type="primary" round size="large" :loading="submitting" :disabled="!selected" style="min-width: 120px" @click="handleSubmit">
            <el-icon><CircleCheck /></el-icon> 提交订单
          </el-button>
        </div>
      </el-form-item>
    </el-form>

    <div style="margin-top: 4px; font-size: 12px; color: #909399; padding-left: 100px">
      <el-icon><InfoFilled /></el-icon>
      提示：输入账号后空格再接密码（支持手机号或用户名）。点击“立即查询”会先验证账号密码是否正确。
    </div>

    <el-alert v-if="submitError" :title="submitError" type="error" show-icon closable style="margin-top: 16px" @close="submitError = ''" />
  </el-card>

  <el-card shadow="never" style="margin-top: 16px">
    <template #header>
      <div style="display: flex; align-items: center; gap: 12px">
        <span style="font-size: 14px; font-weight: 600; color: var(--ink)">查询结果</span>
        <span style="font-size: 14px; font-weight: 600; color: #f56c6c">已选择: {{ selected ? 1 : 0 }} 门课程</span>
        <span v-if="elapsedText" style="font-size: 13px; color: #909399">查询耗时: {{ elapsedText }}</span>
      </div>
    </template>
    <div v-if="!course" style="font-size: 13px; color: #909399; padding: 6px 0">
      暂无查询结果，请输入账号密码后点击“立即查询”。
    </div>
    <div v-else style="padding: 6px 0">
      <el-checkbox v-model="selected" style="height: auto; align-items: flex-start">
        <span style="font-size: 14px; color: var(--ink)">{{ course.course_name }}</span>
      </el-checkbox>
      <div style="font-size: 12px; color: #909399; margin-top: 4px; padding-left: 24px">账号 {{ verifiedAccount }} 验证成功</div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, reactive, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus, Key, InfoFilled, Search, CircleCheck } from '@element-plus/icons-vue'
import { ordersApi } from '@/api'
import { useRouter } from 'vue-router'

const router = useRouter()
const accountInput = ref('')
const verifying = ref(false)
const submitting = ref(false)
const submitError = ref('')
const course = ref(null)
const selected = ref(false)
const verifiedAccount = ref('')
const elapsedText = ref('')
let elapsedTimer = null

const startElapsed = () => {
  const t0 = performance.now()
  elapsedText.value = '0.0 秒'
  elapsedTimer = setInterval(() => {
    elapsedText.value = ((performance.now() - t0) / 1000).toFixed(1) + ' 秒'
  }, 100)
  return t0
}

const stopElapsed = (t0) => {
  if (elapsedTimer) { clearInterval(elapsedTimer); elapsedTimer = null }
  elapsedText.value = ((performance.now() - t0) / 1000).toFixed(2) + ' 秒'
}

const config = reactive({ task_type: 'full' })

onBeforeUnmount(() => {
  if (elapsedTimer) { clearInterval(elapsedTimer); elapsedTimer = null }
})

const parseAccount = () => {
  const account = accountInput.value.trim()
  if (!account) { ElMessage.warning('请输入账号密码'); return null }
  const parts = account.split(/\s+/)
  if (parts.length !== 2) {
    ElMessage.warning('格式错误，请使用: 账号 空格 密码')
    return null
  }
  return account
}

const handleVerify = async () => {
  const account = parseAccount()
  if (!account) return
  submitError.value = ''
  course.value = null
  selected.value = false
  elapsedText.value = ''
  verifying.value = true
  const t0 = startElapsed()
  try {
    const { data } = await ordersApi.verifyAccount(account)
    if (data.success && data.course) {
      course.value = data.course
      verifiedAccount.value = data.account || ''
      selected.value = true
    } else {
      submitError.value = data.message || '账号验证失败'
      ElMessage.error(submitError.value)
    }
  } catch (e) {
    submitError.value = (e && e.code === 'ECONNABORTED')
      ? '查询超时，请稍后重试'
      : '验证失败，请检查后端服务'
    ElMessage.error(submitError.value)
  } finally {
    stopElapsed(t0)
    verifying.value = false
  }
}

const handleSubmit = async () => {
  const account = parseAccount()
  if (!account) return
  if (!selected.value) { ElMessage.warning('请先勾选课程'); return }
  submitError.value = ''
  submitting.value = true
  try {
    // 课程传空数组：由后端遍历所有类别，自动判断学时并补选/刷课
    const { data } = await ordersApi.submit(account, [], {
      task_type: config.task_type,
      video_speed: 1.0,
      enable_quiz: false,
      use_proxy: false,
    })
    if (data.success) {
      ElMessage.success(data.message || '已添加到订单')
      accountInput.value = ''
      course.value = null
      selected.value = false
      router.push('/orders')
    } else {
      submitError.value = data.message || '提交失败'
      ElMessage.error(submitError.value)
    }
  } catch (e) {
    submitError.value = '提交失败，请检查后端服务'
    ElMessage.error(submitError.value)
  } finally {
    submitting.value = false
  }
}
</script>
