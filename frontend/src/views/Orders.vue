<template>
  <el-card style="width: 100%" class="page-anim">
    <template #header>
      <div style="display: flex; justify-content: space-between; align-items: center">
        <h3 style="font-size: 18px; margin: 0; display: flex; align-items: center; gap: 8px; color: var(--ink)">
          <el-icon color="var(--brand)"><List /></el-icon>
          订单管理
        </h3>
        <el-button type="primary" @click="$router.push('/orders/new')">
          <el-icon><Plus /></el-icon>
          新建订单
        </el-button>
      </div>
    </template>

    <!-- 筛选栏 -->
    <div style="margin-bottom: 16px; display: flex; gap: 12px; align-items: center; flex-wrap: wrap">
      <el-input v-model="filterAccount" placeholder="账号" clearable style="width: 150px" @keyup.enter="handleSearch" />
      <el-input v-model="filterOrderId" placeholder="订单ID" clearable style="width: 110px" @keyup.enter="handleSearch" />
      <el-input v-model="filterCourseName" placeholder="课程名" clearable style="width: 180px" @keyup.enter="handleSearch" />
      <el-select v-model="filterStatus" placeholder="全部状态" clearable style="width: 140px" @change="handleSearch">
        <el-option label="等待中" value="pending" />
        <el-option label="运行中" value="running" />
        <el-option label="已完成" value="completed" />
        <el-option label="失败" value="failed" />
        <el-option label="异常" value="abnormal" />
        <el-option label="已取消" value="cancelled" />
      </el-select>
      <el-date-picker
        v-model="filterDateRange"
        type="daterange"
        value-format="YYYY-MM-DD"
        range-separator="至"
        start-placeholder="开始日期"
        end-placeholder="结束日期"
        style="width: 240px"
      />
      <el-button type="primary" @click="handleSearch">
        <el-icon><Search /></el-icon>
        查询
      </el-button>
      <el-button @click="handleReset">重置</el-button>
      <el-button @click="loadOrders">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
      <el-text size="small" type="info" style="margin-left: auto">
        共 {{ total }} 条记录
      </el-text>
    </div>

    <!-- 表格 -->
    <el-table :data="orders" border stripe v-loading="loading" style="width: 100%"
      :header-cell-style="{ background: '#f5f7fa', color: '#303133', fontWeight: 600 }">
      <el-table-column prop="id" label="订单ID" min-width="70" align="center" />
      <el-table-column label="账号" min-width="120">
        <template #default="{ row }">
          <div>{{ row.account }}</div>
          <div style="color: #909399; font-size: 12px">{{ row.task_type === 'full' ? '全自动' : row.task_type }}</div>
        </template>
      </el-table-column>
      <el-table-column label="平台" min-width="110" align="center">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">江西智慧教育</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="course_name" label="课程名" min-width="160" show-overflow-tooltip />
      <el-table-column label="状态" min-width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="statusTagType(row.status)" size="small">
            {{ statusMap[row.status] || row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="课程进度" min-width="200">
        <template #default="{ row }">
          <div v-if="row.courses && row.courses[0]" style="font-size: 12px; color: #606266; margin-bottom: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
            <el-icon v-if="row.status === 'running'" style="vertical-align: -2px"><Loading /></el-icon>
            {{ row.courses[0].current_chapter || '—' }}
          </div>
          <el-progress
            :percentage="orderPercent(row)"
            :stroke-width="10"
            :status="row.status === 'completed' ? 'success' : row.status === 'failed' ? 'exception' : undefined"
          >
            <span>{{ orderPercent(row) }}%</span>
          </el-progress>
        </template>
      </el-table-column>
      <el-table-column prop="remark" label="备注" min-width="200" show-overflow-tooltip>
        <template #default="{ row }">
          {{ row.remark || '—' }}
        </template>
      </el-table-column>
      <el-table-column label="创建时间" min-width="160">
        <template #default="{ row }">
          {{ formatTime(row.created_at) }}
        </template>
      </el-table-column>
      <el-table-column label="操作" min-width="300" fixed="right">
        <template #default="{ row }">
          <el-button type="primary" link @click="handleDetail(row)">
            <el-icon><View /></el-icon>
            详情
          </el-button>
          <el-button
            v-if="['pending', 'completed', 'cancelled', 'failed', 'abnormal'].includes(row.status)"
            type="success" link @click="handleRetry(row)">
            <el-icon><VideoPlay /></el-icon>
            补刷
          </el-button>
          <el-button v-if="['running', 'retrying'].includes(row.status)" type="danger" link @click="handleStop(row)">
            <el-icon><VideoPause /></el-icon>
            {{ row.status === 'retrying' ? '取消' : '停止' }}
          </el-button>
          <el-button type="danger" link @click="handleDelete(row)">
            <el-icon><Delete /></el-icon>
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div style="margin-top: 16px; text-align: right">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadOrders"
        @current-change="loadOrders"
      />
    </div>

    <!-- 详情弹窗 -->
    <el-dialog
      v-model="detailVisible"
      :title="`订单 #${detailOrder.id} 详情`"
      width="720px"
      destroy-on-close
      top="5vh"
    >
      <template v-if="detailOrder.id">
        <el-descriptions :column="3" border style="margin-bottom: 20px">
          <el-descriptions-item label="账号">{{ detailOrder.account }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="statusTagType(detailOrder.status)" size="small">
              {{ statusMap[detailOrder.status] || detailOrder.status }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="任务类型">{{ detailOrder.task_type === 'full' ? '全自动' : detailOrder.task_type }}</el-descriptions-item>
          <el-descriptions-item label="课程名">{{ detailOrder.course_name }}</el-descriptions-item>
          <el-descriptions-item label="课程进度">
            {{ detailOrder.done_courses }}/{{ detailOrder.total_courses }}
          </el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ formatTime(detailOrder.created_at) }}</el-descriptions-item>
          <el-descriptions-item label="更新时间">{{ formatTime(detailOrder.updated_at) }}</el-descriptions-item>
        </el-descriptions>

        <!-- 课程进度表 -->
        <el-card v-if="detailCourses.length" shadow="never" style="border: 1px solid #ebeef5; border-radius: 8px; margin-bottom: 16px">
          <template #header>
            <span style="font-weight: 600; font-size: 14px">课程进度明细</span>
          </template>
          <el-table :data="detailCourses" border stripe size="small" style="width: 100%">
            <el-table-column prop="course_name" label="课程名称" min-width="180" />
            <el-table-column prop="category_name" label="类别" min-width="100" />
            <el-table-column label="当前章节" min-width="160" show-overflow-tooltip>
              <template #default="{ row: cr }">
                <span v-if="cr.status === 'running' && cr.current_chapter">{{ cr.current_chapter }}</span>
                <el-text v-else type="placeholder">—</el-text>
              </template>
            </el-table-column>
            <el-table-column label="状态" min-width="90" align="center">
              <template #default="{ row: cr }">
                <el-tag :type="statusTagType(cr.status)" size="small">{{ statusMap[cr.status] || cr.status }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="进度" min-width="120" align="center">
              <template #default="{ row: cr }">
                <el-progress
                  :percentage="coursePercent(cr)"
                  :stroke-width="8"
                  :status="cr.status === 'completed' ? 'success' : cr.status === 'failed' ? 'exception' : undefined"
                />
              </template>
            </el-table-column>
          </el-table>
        </el-card>

        <!-- 弹窗内操作按钮 -->
        <div style="display: flex; gap: 8px; margin-bottom: 16px">
          <el-button
            v-if="['completed', 'cancelled', 'failed', 'abnormal'].includes(detailOrder.status)"
            type="warning"
            @click="handleRetry(detailOrder); detailVisible = false"
          >重试/补刷</el-button>
          <el-button
            v-if="['running', 'retrying'].includes(detailOrder.status)"
            type="danger"
            @click="handleStop(detailOrder); detailVisible = false"
          >{{ detailOrder.status === 'retrying' ? '取消' : '停止' }}</el-button>
          <el-button type="danger" plain @click="handleDelete(detailOrder)">删除订单</el-button>
          <el-button type="primary" @click="goDetail(detailOrder.id)" style="margin-left: auto">
            <el-icon><Document /></el-icon>
            查看实时日志
          </el-button>
        </div>
      </template>
      <div v-else v-loading="detailLoading" style="min-height: 120px" />

      <template #footer>
        <el-button @click="closeDetail">关闭</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { List, Plus, Refresh, Search, View, VideoPause, VideoPlay, Document, Loading, Delete } from '@element-plus/icons-vue'
import { ordersApi } from '@/api'

const router = useRouter()

const loading = ref(false)
const orders = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const filterStatus = ref('')
const filterAccount = ref('')
const filterOrderId = ref('')
const filterCourseName = ref('')
const filterDateRange = ref(null)

// ----- 详情弹窗 -----
const detailVisible = ref(false)
const detailLoading = ref(false)
const detailOrder = ref({})
const detailCourses = ref([])

const statusMap = {
  pending: '等待中',
  retrying: '补刷中',
  running: '运行中',
  completed: '已完成',
  failed: '失败',
  abnormal: '异常',
  cancelled: '已取消',
  skipped: '已跳过',
}

const statusTagType = (s) => {
  const map = { pending: 'warning', retrying: 'warning', running: 'primary', completed: 'success', failed: 'danger', abnormal: 'warning', cancelled: 'info', skipped: 'info' }
  return map[s] || 'info'
}

const formatTime = (t) => {
  if (!t) return '-'
  return new Date(t).toLocaleString('zh-CN')
}

// 进度百分比：已完成任务点 + 当前任务点内进度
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

// 订单级进度：多课程时按任务点汇总
const orderPercent = (row) => {
  const courses = row.courses || []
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
}

const loadOrders = async () => {
  loading.value = true
  try {
    const params = {
      page: page.value,
      page_size: pageSize.value,
      status: filterStatus.value || undefined,
      account: filterAccount.value.trim() || undefined,
      order_id: /^\d+$/.test(filterOrderId.value.trim()) ? filterOrderId.value.trim() : undefined,
      course_name: filterCourseName.value.trim() || undefined,
    }
    if (filterDateRange.value && filterDateRange.value.length === 2) {
      params.date_from = filterDateRange.value[0]
      params.date_to = filterDateRange.value[1]
    }
    const { data } = await ordersApi.list(params)
    orders.value = data.items || []
    total.value = data.total || 0
  } catch {
    // handled by interceptor
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  if (filterOrderId.value.trim() && !/^\d+$/.test(filterOrderId.value.trim())) {
    ElMessage.warning('订单ID 必须为数字')
    return
  }
  page.value = 1
  loadOrders()
}

const handleReset = () => {
  filterStatus.value = ''
  filterAccount.value = ''
  filterOrderId.value = ''
  filterCourseName.value = ''
  filterDateRange.value = null
  page.value = 1
  loadOrders()
}

// 详情弹窗 — 运行中自动刷新进度
let detailRefreshTimer = null
let currentDetailId = null

const refreshDetail = async () => {
  if (!detailVisible.value || !currentDetailId) return
  try {
    const { data } = await ordersApi.detail(currentDetailId)
    detailOrder.value = data
    detailCourses.value = data.courses || []
    if (data.status !== 'running' && detailRefreshTimer) {
      clearInterval(detailRefreshTimer)
      detailRefreshTimer = null
    }
  } catch { /* 静默失败 */ }
}

const handleDetail = async (row) => {
  detailVisible.value = true
  detailLoading.value = true
  currentDetailId = row.id
  try {
    const { data } = await ordersApi.detail(row.id)
    detailOrder.value = data
    detailCourses.value = data.courses || []
    if (data.status === 'running') {
      if (detailRefreshTimer) clearInterval(detailRefreshTimer)
      detailRefreshTimer = setInterval(refreshDetail, 2000)
    }
  } catch {
    ElMessage.error('获取订单详情失败')
    detailVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

const closeDetail = () => {
  detailVisible.value = false
  if (detailRefreshTimer) {
    clearInterval(detailRefreshTimer)
    detailRefreshTimer = null
  }
  currentDetailId = null
}

const goDetail = (id) => {
  closeDetail()
  router.push(`/orders/${id}`)
}

const handleStop = async (row) => {
  try { await ElMessageBox.confirm(`确认停止正在运行的订单 #${row.id}？\n停止后可从列表重新补刷`, '确认停止', { type: 'warning', confirmButtonText: '停止' }) } catch { return }
  try {
    const { data } = await ordersApi.cancel(row.id)
    data.success && (ElMessage.success('订单已停止'), loadOrders())
  } catch {}
}

const handleDelete = async (row) => {
  try {
    await ElMessageBox.confirm(
      `确认删除订单 #${row.id}（账号 ${row.account}）？将同时删除该订单的课程进度与全部日志，不可恢复。`,
      '删除订单',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch { return }
  try {
    const { data } = await ordersApi.remove(row.id)
    if (data.success) {
      ElMessage.success(data.message || '订单已删除')
      if (detailVisible.value && currentDetailId === row.id) closeDetail()
      loadOrders()
    } else {
      ElMessage.error(data.message || '删除失败')
    }
  } catch {}
}

const handleRetry = async (row) => {
  try { await ElMessageBox.confirm(`确认补刷订单 #${row.id}？`, '确认补刷', { type: 'info', confirmButtonText: '补刷' }) } catch { return }
  try {
    const { data } = await ordersApi.retry(row.id)
    data.success && (ElMessage.success('订单已重新加入队列'), loadOrders())
  } catch {}
}

let timer = null
onMounted(() => {
  loadOrders()
  timer = setInterval(() => {
    if (orders.value.some(o => o.status === 'running')) {
      loadOrders()
    }
  }, 5000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
  if (detailRefreshTimer) clearInterval(detailRefreshTimer)
})
</script>
