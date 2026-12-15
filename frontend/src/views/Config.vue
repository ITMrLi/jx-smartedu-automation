<template>
  <el-card class="page-anim">
    <template #header>
      <h3 style="font-size: 18px; margin: 0; font-weight: 600; display: flex; align-items: center; gap: 8px; color: var(--ink)">
        <el-icon color="var(--brand)"><Setting /></el-icon>
        系统配置
      </h3>
    </template>

    <el-descriptions :column="1" border>
      <el-descriptions-item label="平台">
        <el-tag type="primary" effect="plain">江西智慧教育平台</el-tag>
      </el-descriptions-item>
      <el-descriptions-item label="订单模型">
        一个账号 = 一条订单；提交后自动检测学时，不足自动补选，够了直接学习
      </el-descriptions-item>
      <el-descriptions-item label="多账号并发">
        不同账号并行执行（独立 asyncio 任务）；同一账号串行（平台单学习槽位，多会话会互相踢线）
      </el-descriptions-item>
      <el-descriptions-item label="进度上报间隔">
        60 秒（服务端校验真实到达间隔，间隔不足的上报不计入）
      </el-descriptions-item>
      <el-descriptions-item label="考核要求">
        人工智能课 10 学时 / 其他通识课 10 学时 / 专业课 40 学时
      </el-descriptions-item>
      <el-descriptions-item label="管理员账号">
        由后端环境变量 JX_ADMIN_USER / JX_ADMIN_PASS 配置（默认 admin / admin123）
      </el-descriptions-item>
      <el-descriptions-item label="并发上限">
        由后端环境变量 JX_MAX_SLOTS 配置（0 = 不限制）
      </el-descriptions-item>
    </el-descriptions>

    <el-alert
      type="info"
      :closable="false"
      show-icon
      style="margin-top: 20px"
      title="所有会话凭证（u-token / 验证码 id / 登录 token）均在运行时动态获取，不落盘、不写配置。"
    />
  </el-card>
</template>

<script setup>
import { Setting } from '@element-plus/icons-vue'
</script>
