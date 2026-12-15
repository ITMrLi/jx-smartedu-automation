<template>
  <el-card class="page-anim">
    <template #header>
      <div style="display: flex; justify-content: space-between; align-items: center">
        <h3 style="font-size: 18px; margin: 0; display: flex; align-items: center; gap: 4px; color: var(--ink)">
          <el-button text @click="$router.push('/orders')">
            <el-icon><ArrowLeft /></el-icon>
          </el-button>
          订单 #{{ order.id }} 详情
        </h3>
        <el-tag :type="statusTagType(order.status)" size="large" effect="dark">
          {{ statusMap[order.status] || order.status }}
        </el-tag>
      </div>
    </template>

    <!-- 订单概览 -->
    <el-descriptions :column="3" border style="margin-bottom: 24px">
      <el-descriptions-item label="账号">{{ order.account }}</el-descriptions-item>
      <el-descriptions-item label="创建时间">{{ formatTime(order.created_at) }}</el-descriptions-item>
      <el-descriptions-item label="更新时间">{{ formatTime(order.updated_at) }}</el-descriptions-item>
      <el-descriptions-item label="课程进度">
        <div style="display: flex; align-items: center; gap: 8px">
          <el-progress
            :percentage="orderPercent"
            :stroke-width="8"
            style="flex: 1; min-width: 90px"
            :status="order.status === 'completed' ? 'success' : order.status === 'failed' ? 'exception' : undefined"
          />
          <span style="white-space: nowrap; color: #909399; font-size: 12px">失败 {{ order.failed_courses }}</span>
        </div>
        <div
          v-if="order.courses && order.courses[0] && (order.status === 'running' || order.status === 'pending') && order.courses[0].current_chapter"
          style="margin-top: 4px; font-size: 12px; color: #606266; white-space: nowrap; overflow: hidden; text-overflow: ellipsis"
        >
          <el-icon v-if="order.status === 'running'" style="vertical-align: -2px"><Loading /></el-icon>
          {{ order.courses[0].current_chapter }}
        </div>
      </el-descriptions-item>
      <el-descriptions-item label="配置">
        {{ taskTypeLabel }} | 上报间隔 {{ order.report_rate }}s
      </el-descriptions-item>
    </el-descriptions>

    <!-- 操作按钮 -->
    <div style="margin-bottom: 24px">
      <el-button v-if="order.status === 'pending'" type="danger" @click="handleCancel">取消订单</el-button>
      <el-button v-if="order.status === 'failed' || order.status === 'cancelled' || order.status === 'abnormal'" type="warning" @click="handleRetry">重试订单</el-button>
      <el-button type="danger" plain @click="handleDelete">删除订单</el-button>
    </div>

    <!-- 课程进度 -->
    <el-card shadow="never" style="margin-bottom: 24px; border: 1px solid #ebeef5; border-radius: 8px">
      <template #header>
        <div style="font-size: 15px; font-weight: 600; color: #303133">
          <el-icon><Notebook /></el-icon>
          课程进度
        </div>
      </template>
      <el-table :data="order.courses" border stripe style="width: 100%">
        <el-table-column prop="course_name" label="课程名称" min-width="200" />
        <el-table-column prop="category_name" label="类别" width="120" />
        <el-table-column label="当前章节" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="(row.status === 'running' || row.status === 'pending') && row.current_chapter">
              <el-icon v-if="row.status === 'running'" style="vertical-align: -2px"><Loading /></el-icon>
              {{ row.current_chapter }}
            </span>
            <el-text v-else type="placeholder">—</el-text>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">
              {{ statusMap[row.status] || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="进度" width="150">
          <template #default="{ row }">
            <el-progress
              :percentage="coursePercent(row)"
              :stroke-width="10"
              :status="row.status === 'completed' ? 'success' : row.status === 'failed' ? 'exception' : undefined"
            >
              <span>{{ coursePercent(row) }}%</span>
            </el-progress>
          </template>
        </el-table-column>
        <el-table-column prop="error_msg" label="错误信息" min-width="150">
          <template #default="{ row }">
            <el-text v-if="row.error_msg" type="danger" size="small">{{ row.error_msg }}</el-text>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 实时日志 -->
    <el-card shadow="never" style="border: 1px solid #ebeef5; border-radius: 8px; overflow: hidden">
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <div style="font-size: 15px; font-weight: 600; color: #303133">
            <el-icon><Document /></el-icon>
            {{ logStream ? '实时日志 (' + logs.length + ' 条)' : '执行日志' }}
          </div>
          <el-button size="small" type="danger" plain :disabled="logs.length === 0" @click="handleClearLogs">
            <el-icon><Delete /></el-icon>
            清除日志
          </el-button>
        </div>
      </template>

      <!-- 日志终端 -->
      <div
        ref="logContainer"
        @scroll="handleLogScroll"
        style="background: #1e2430; color: #cdd6f4; border-radius: 8px;
               padding: 18px 20px; min-height: 200px; max-height: 60vh; overflow-y: auto;
               font-family: 'Cascadia Code', 'Fira Code', 'Consolas', 'Courier New', monospace;
               font-size: 13px; line-height: 1.9; box-shadow: inset 0 1px 3px rgba(0,0,0,.25)"
      >
        <div v-if="logs.length === 0 && !logStream && !liveProgress" style="color: #6c7086; text-align: center; padding: 24px 0">
          暂无日志输出
        </div>
        <div v-for="(log, idx) in logs" :key="idx" style="padding: 1px 0">
          <span style="color: #6c7086; margin-right: 10px; font-size: 12px">
            {{ log.created_at ? fmtLogTime(log.created_at) : '--:--:--' }}
          </span>
          <span :style="logLevelBadge(log.level)" style="display: inline-block; min-width: 48px; text-align: center; font-size: 11px; font-weight: 600; padding: 0 6px; border-radius: 3px; margin-right: 8px">
            {{ log.level }}
          </span>
          <span :style="{ color: logTextColor(log.level) }">{{ log.message }}</span>
        </div>
        <!-- 单条实时进度（SSE progress 事件驱动，不写入日志表） -->
        <div v-if="liveProgress" style="padding: 1px 0; display: flex; align-items: center; gap: 8px; min-width: 0">
          <span style="color: #6c7086; font-size: 12px; flex-shrink: 0">{{ liveProgress.time }}</span>
          <span :style="logLevelBadge('INFO')" style="display: inline-block; min-width: 48px; text-align: center; font-size: 11px; font-weight: 600; padding: 0 6px; border-radius: 3px; flex-shrink: 0">INFO</span>
          <span :title="liveProgress.chapter" style="color: #cdd6f4; flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
            [学习] {{ liveProgress.chapter }}
          </span>
          <el-progress
            :percentage="liveProgress.percent"
            :stroke-width="10"
            :show-text="false"
            :status="liveProgress.percent >= 100 ? 'success' : undefined"
            style="width: 140px; flex-shrink: 0"
          />
          <span style="color: #cdd6f4; font-size: 12px; flex-shrink: 0">
            {{ liveProgress.second }}/{{ liveProgress.duration }}s {{ liveProgress.percent }}%
          </span>
        </div>
      </div>

      <!-- SSE 状态指示器 -->
      <div v-if="logStream" style="margin-top: 10px; display: flex; align-items: center; gap: 6px; font-size: 12px; color: #67c23a">
        <span style="display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #67c23a; animation: pulse 1.5s infinite" />
        SSE 实时连接中...
      </div>
    </el-card>
  </el-card>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, Notebook, Document, Loading, Delete } from '@element-plus/icons-vue'
import { ordersApi } from '@/api'
import { useRouter } from 'vue-router'

const router = useRouter()

const props = defineProps({
  id: { type: [String, Number], required: true },
})

const order = reactive({
  id: 0, account: '', status: '', total_courses: 0, done_courses: 0, failed_courses: 0,
  task_type: 'full', enable_quiz: false, video_speed: '1.0', report_rate: 60,
  created_at: '', updated_at: '', courses: [],
})

const taskTypeMap = { full: '全自动（检测学时+补选+学习）' }
const taskTypeLabel = computed(() => taskTypeMap[order.task_type] || '全自动')

const coursePercent = (c) => {
  if (!c) return 0
  const total = c.total_points || 0
  if (total > 0) {
    const done = c.done_points || 0
    const cur = Math.min(100, c.current_percent || 0) / 100
    return Math.min(100, Math.floor((done + cur) / total * 100))
  }
  const done = (c.video_done || 0) + (c.quiz_done || 0)
  const legacyTotal = (c.video_total || 0) + (c.quiz_total || 0)
  if (!legacyTotal) return 0
  return Math.min(100, Math.round(done / legacyTotal * 100))
}

const orderPercent = computed(() => {
  const courses = order.courses || []
  if (!courses.length) return 0
  let done = 0, total = 0
  for (const c of courses) {
    total += c.total_points || 0
    done += c.done_points || 0
  }
  if (total > 0) return Math.min(100, Math.floor(done / total * 100))
  const legacyDone = courses.reduce((s, c) => s + (c.video_done || 0) + (c.quiz_done || 0), 0)
  const legacyTotal = courses.reduce((s, c) => s + (c.video_total || 0) + (c.quiz_total || 0), 0)
  return legacyTotal ? Math.min(100, Math.round(legacyDone / legacyTotal * 100)) : 0
})

const logs = ref([])
const liveProgress = ref(null)
let progressFromStream = false
const MAX_LOGS = 2000
const logContainer = ref(null)
let logStream = false
let eventSource = null
let scrollScheduled = false
let stickToBottom = true
let pendingLogs = []
let flushScheduled = false

const flushPending = () => {
  flushScheduled = false
  if (pendingLogs.length === 0) return
  const batch = pendingLogs
  pendingLogs = []
  const merged = logs.value.concat(batch)
  logs.value = merged.length > MAX_LOGS ? merged.slice(merged.length - MAX_LOGS) : merged
  scrollLogs()
}

const statusMap = { pending: '等待中', retrying: '补刷中', running: '运行中', completed: '已完成', failed: '失败', abnormal: '异常', cancelled: '已取消', skipped: '已跳过' }
const statusTagType = (s) => ({ pending: 'warning', retrying: 'warning', running: 'primary', completed: 'success', failed: 'danger', abnormal: 'warning', cancelled: 'info', skipped: 'info' }[s] || 'info')

const logLevelBadge = (level) => {
  const map = {
    INFO:  { background: '#313a4e', color: '#a6adc8' },
    WARN:  { background: '#3d3520', color: '#e6b450' },
    ERROR: { background: '#3d2027', color: '#f38ba8' },
    DEBUG: { background: '#2a3040', color: '#7f849c' },
  }
  return map[level] || map.INFO
}

const logTextColor = (level) => {
  const map = { INFO: '#cdd6f4', WARN: '#f9e2af', ERROR: '#f38ba8', DEBUG: '#a6adc8' }
  return map[level] || '#cdd6f4'
}

const fmtLogTime = (t) => {
  if (!t) return '--:--:--'
  return new Date(t).toTimeString().slice(0, 8)
}

const formatTime = (t) => {
  if (!t) return '-'
  return new Date(t).toLocaleString('zh-CN')
}

const setLiveProgress = (p, timeText) => {
  if (!p || !p.chapter || !(Number(p.duration) > 0)) return
  liveProgress.value = {
    chapter: p.chapter,
    second: Math.max(0, Number(p.second) || 0),
    duration: Number(p.duration) || 0,
    percent: Math.max(0, Math.min(100, Number(p.percent) || 0)),
    time: timeText || new Date().toTimeString().slice(0, 8),
  }
}

const restoreProgressFromOrder = () => {
  if (progressFromStream) return
  const courses = order.courses || []
  if (!courses.length) { liveProgress.value = null; return }
  let row = courses.find((c) => c.status === 'running' && c.current_chapter && (c.current_duration || 0) > 0)
  if (!row) {
    const candidates = courses.filter((c) => c.current_chapter && (c.current_duration || 0) > 0)
    row = candidates[candidates.length - 1]
  }
  if (!row) { liveProgress.value = null; return }
  setLiveProgress({
    chapter: row.current_chapter,
    second: row.current_second || 0,
    duration: row.current_duration || 0,
    percent: row.current_percent || 0,
  }, order.updated_at ? fmtLogTime(order.updated_at) : '')
}

const loadOrder = async () => {
  try { const { data } = await ordersApi.detail(props.id); Object.assign(order, data); restoreProgressFromOrder() } catch {}
}
const loadLogs = async () => {
  try {
    const data = (await ordersApi.logs(props.id)).data || []
    logs.value = data.slice(-MAX_LOGS)
    stickToBottom = true
    scrollLogs()
  } catch {}
}
const handleClearLogs = async () => {
  try {
    await ElMessageBox.confirm(
      `确认清除订单 #${props.id} 的全部日志？清除后不可恢复${logStream ? '；订单运行中，之后新产生的日志仍会继续显示' : ''}`,
      '清除日志',
      { type: 'warning', confirmButtonText: '清除', cancelButtonText: '取消' }
    )
  } catch { return }
  try {
    const { data } = await ordersApi.clearLogs(props.id)
    logs.value = []
    pendingLogs = []
    stickToBottom = true
    ElMessage.success(data?.message || '日志已清除')
  } catch {}
}
const handleLogScroll = (event) => {
  const el = event.currentTarget
  stickToBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 48
}
const scrollLogs = () => {
  if (scrollScheduled) return
  scrollScheduled = true
  requestAnimationFrame(() => {
    scrollScheduled = false
    const el = logContainer.value
    if (el && stickToBottom) el.scrollTop = el.scrollHeight
  })
}

const startLogStream = () => {
  if (eventSource) return
  const token = localStorage.getItem('jx_token') || ''
  eventSource = new EventSource(`/api/orders/${props.id}/logs/stream?token=${encodeURIComponent(token)}`)
  logStream = true
  eventSource.onmessage = (event) => {
    try {
      const log = JSON.parse(event.data)
      if (log.done) { closeLogStream(); loadOrder(); loadLogs(); return }
      pendingLogs.push({ level: log.level, message: log.message, course_id: log.course_id, created_at: log.created_at })
      if (!flushScheduled) {
        flushScheduled = true
        requestAnimationFrame(flushPending)
      }
    } catch {}
  }
  eventSource.addEventListener('progress', (event) => {
    try {
      const p = JSON.parse(event.data)
      progressFromStream = true
      setLiveProgress(p)
    } catch {}
  })
  eventSource.onerror = () => closeLogStream()
}

const closeLogStream = () => {
  if (eventSource) { eventSource.close(); eventSource = null }
  logStream = false
  progressFromStream = false
  if (pendingLogs.length) flushPending()
  flushScheduled = false
}

const handleCancel = async () => {
  try { await ElMessageBox.confirm(`确认取消订单 #${props.id}？`, '提示', { type: 'warning' }) } catch { return }
  try { await ordersApi.cancel(props.id); ElMessage.success('订单已取消'); loadOrder() } catch {}
}

const handleDelete = async () => {
  try {
    await ElMessageBox.confirm(
      `确认删除订单 #${order.id}？将同时删除该订单的课程进度与全部日志，不可恢复。`,
      '删除订单',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch { return }
  try {
    const { data } = await ordersApi.remove(order.id)
    if (data.success) {
      ElMessage.success(data.message || '订单已删除')
      closeLogStream()
      stopProgressPoll()
      router.push('/orders')
    } else {
      ElMessage.error(data.message || '删除失败')
    }
  } catch {}
}

const handleRetry = async () => {
  try { await ElMessageBox.confirm(`确认重试订单 #${props.id}？`, '提示', { type: 'info' }) } catch { return }
  try { await ordersApi.retry(props.id); ElMessage.success('订单已重新加入队列'); loadOrder() } catch {}
}

let progressTimer = null
const startProgressPoll = () => {
  if (progressTimer) return
  progressTimer = setInterval(async () => {
    await loadOrder()
    if (order.status !== 'running' && order.status !== 'pending') stopProgressPoll()
  }, 3000)
}
const stopProgressPoll = () => {
  if (progressTimer) { clearInterval(progressTimer); progressTimer = null }
}

onMounted(async () => {
  await loadOrder(); await loadLogs()
  if (order.status === 'running' || order.status === 'pending') { startLogStream(); startProgressPoll() }
})

watch(() => order.status, (s) => {
  if (s === 'running' || s === 'pending') { startLogStream(); startProgressPoll() }
  else { closeLogStream(); stopProgressPoll(); loadOrder(); loadLogs() }
})

onUnmounted(() => { closeLogStream(); stopProgressPoll() })
</script>

<style>
@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: .4; }
}
</style>
