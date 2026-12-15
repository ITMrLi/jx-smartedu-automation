# 江西智慧教育平台 · 学习订单管理系统

针对江西智慧教育平台（ttcdw.cn）培训项目的自动化学习订单管理系统：输入账号密码创建订单，程序登录后**动态解析账号所属项目/学习段/课程类别**，自动核对已选学时、按需随机补选课程、按平台真实上报间隔完成视频学习，并提供 Web 界面查看订单状态、课程进度、实时日志与单条视频进度条。

> 本项目仅供学习与技术交流使用，请遵守目标平台的用户协议与相关法律法规，勿用于违规刷课或商业用途。

---

## 功能特性

- **一账号一订单**：提交后自动检测学时 → 不足自动补选 → 够了直接学习；不同账号并发执行，同一账号互斥串行。
- **账号级动态解析**：项目 ID、学习段 ID、课程类别 itemId 全部在登录后向平台实时查询，不再写死任何项目常量；旧项目账号与新项目账号均可适配。
- **自动选课**：按 `assessNumTimes / convertNum × convertHour` 计算目标学时（45 分钟 = 1 学时），已达标跳过；未达标从可选课程池随机补选，使总学时落入 `[目标, 目标+1)` 区间。
- **自动学习管道**：拉取课程视频目录、跳过已完成视频、按真实 60 秒步进上报进度，处理平台学习槽位 3003 冲突与网络超时重试。
- **订单备注（程序自动生成）**：随订单状态联动，展示日志结论（如「账号密码错误」「非项目学员，无权限」「正在学习《章节》」等），非人工填写。
- **实时日志 + 单条视频进度条**：订单详情页通过 SSE 接收追加日志，并在日志面板底部固定展示一条由 `el-progress` 渲染的实时视频进度（`1 条`、原地刷新、不写入日志表）。
- **Web 管理界面**：登录、新建订单、订单筛选/列表、订单详情（课程进度、实时日志、清除日志）、系统配置说明。
- **自动建表与轻量迁移**：启动时自动建表、为旧库追加新列、回填历史备注，无需手动执行 SQL。

---

## 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.10+、FastAPI、SQLAlchemy 2.x（同步 + SQLite）、Pydantic v2、Uvicorn |
| 前端 | Vue 3、Vite 5、Element Plus、Vue Router、Pinia、Axios |
| 平台自动化 | Python 标准库 `urllib` / `http.cookiejar`、纯 Python SM4-CBC 加密（无第三方加密依赖） |

---

## 目录结构

```text
.
├── backend/                     # FastAPI 后端
│   ├── main.py                  # 应用入口、启动/重启逻辑、静态前端托管
│   ├── config.py                # 环境变量与默认配置（端口、DB、管理员、并发上限）
│   ├── database.py              # SQLite 引擎、会话、建表与启动迁移
│   ├── models.py                # orders / order_courses / order_logs 模型
│   ├── schemas.py               # Pydantic 请求/响应模型
│   ├── auth.py                  # 内存态 Bearer 令牌鉴权
│   ├── crypto.py                # SM4 密码解密（配对 login.py 加密）
│   ├── routers/
│   │   ├── auth.py              # /api/login、/api/status
│   │   └── orders.py            # 查课/验账号/提交/列表/详情/补刷/取消/删除/日志/SSE
│   └── services/
│       ├── project_ctx.py       # 账号级项目/学习段/类别动态解析
│       ├── remark.py            # 订单备注文案、失败归类、历史回填
│       ├── jx_pipeline.py       # 单账号学习管道（登录→解析→补选→学习）
│       ├── order_runner.py      # 订单执行器（状态流转、备注写入、进度落库）
│       └── order_scheduler.py   # asyncio 调度器（并发 + 账号级互斥）
├── frontend/                    # Vue 3 前端
│   ├── src/
│   │   ├── views/
│   │   │   ├── Login.vue        # 登录页
│   │   │   ├── OrderCreate.vue  # 新建订单（账号验证 + 提交）
│   │   │   ├── Orders.vue       # 订单列表（筛选/状态/备注/进度/操作）
│   │   │   ├── OrderDetail.vue  # 订单详情（课程进度/实时日志/视频进度条）
│   │   │   ├── Config.vue       # 系统配置说明
│   │   │   └── Layout.vue       # 布局与导航
│   │   ├── api/index.js         # Axios 封装与接口方法
│   │   ├── router/index.js      # 前端路由与登录守卫
│   │   └── stores/auth.js       # 令牌存储
│   ├── dist/                    # 构建产物（后端直接托管，已提交）
│   ├── vite.config.js           # 开发端口 5174，/api 代理到 127.0.0.1:8867
│   └── package.json
├── data/                        # SQLite 数据目录（.gitignore 已排除）
│   └── jx_orders.db
├── curl/                        # 平台接口抓包记录（参考；大抓包已忽略）
├── login.py                     # 平台登录（SM4 加密 + 验证码接口 + 默认配置）
├── auto_select.py               # 旧版独立选课脚本（保留参考）
├── course_query.py              # 旧版独立课程查询脚本（保留参考）
├── study_video.py               # 旧版独立学习脚本（保留参考）
├── start.bat                    # Windows 一键启动（检查前端构建、结束旧进程、启动服务）
└── README.md
```

---

## 环境要求

- Windows / Linux / macOS 均可运行；`start.bat` 面向 Windows。
- **Python ≥ 3.10**（实测 3.11.0）
- **Node.js ≥ 18** 与 npm（仅重新构建前端时需要；`frontend/dist` 已提交，可直接运行）
- 后端第三方依赖：`fastapi`、`uvicorn`、`sqlalchemy`、`pydantic`

```bash
pip install fastapi uvicorn sqlalchemy pydantic
```

---

## 快速开始

### 1. 启动后端（同时托管前端）

Windows 推荐直接双击 `start.bat`：它会检查前端构建产物（缺失时自动安装依赖并构建）、结束占用 8867 端口的旧进程、启动 Uvicorn 并打开浏览器。

也可以手动启动（在仓库根目录执行）：

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8867
# 或
python -m backend.main
```

启动后访问：<http://127.0.0.1:8867>

默认管理员账号：

- 用户名：`admin`
- 密码：`admin123`

生产/公网部署请通过环境变量 `JX_ADMIN_USER`、`JX_ADMIN_PASS` 修改默认口令。

> 首次启动会自动创建 `data/jx_orders.db`；已有旧库会自动追加 `orders.remark`、`order_courses.current_second`、`order_courses.current_duration` 列并回填历史备注，无需手动迁移。

### 2. 前端开发模式（可选）

```bash
cd frontend
npm install
npm run dev      # http://localhost:5174，/api 代理到 127.0.0.1:8867
```

修改前端源码后需重新构建，后端托管的是 `frontend/dist`：

```bash
cd frontend
npm run build
```

---

## 配置说明

### 后端环境变量（`backend/config.py`）

| 变量 | 默认值 | 说明 |
|---|---|---|
| `JX_DB_URL` | `sqlite:///<项目根>/data/jx_orders.db` | SQLAlchemy 数据库连接串 |
| `JX_ADMIN_USER` | `admin` | Web 管理员用户名 |
| `JX_ADMIN_PASS` | `admin123` | Web 管理员密码（部署前务必修改） |
| `JX_PORT` | `8867` | 服务端口（`start.bat` 内固定使用 8867） |
| `JX_MAX_SLOTS` | `0` | 同时运行的订单数上限，`0` 表示不限制 |

### 平台登录静态参数（`login.py` 的 `DEFAULTS`）

| 字段 | 说明 |
|---|---|
| `base_url` / `redirect` | 统一身份认证（SSO）地址与登录后跳转地址 |
| `username` / `password` | 平台账号密码（订单执行时由订单里的账号密码覆盖） |
| `device_fingerprint` | SSO 登录设备指纹 |
| `sm4_key` / `sm4_iv` | 登录密码 SM4-CBC 加密所需密钥与 IV |

> 所有会话凭证（`u-token`、验证码 id、Web Bearer 令牌）均在运行时动态获取，仅保存在内存/临时会话中，不落盘、不写入配置。

---

## 使用流程

1. **登录**：访问首页，用管理员账号登录（令牌保存在浏览器 `localStorage`，有效期 24 小时；后端重启后内存令牌失效需重新登录）。
2. **新建订单**：
   - 在输入框按 `账号 空格 密码` 格式填写；点击「立即查询」调用账号验证（SSO 登录 + 动态解析所属项目），成功后显示「培训学习」可勾选课程；
   - 点击「提交订单」创建订单（提交时课程数组为空，表示由后端按账号实际解析出的全部课程类别自动检测学时、补选并学习）。
3. **订单列表**：
   - 列：订单ID、账号（含任务类型）、平台、课程名、状态、课程进度、**备注**、创建时间、操作；
   - 支持按账号、订单ID、课程名、状态、日期范围筛选与刷新；
   - 操作：详情、补刷（`pending/completed/cancelled/failed/abnormal`）、停止/取消（`running/retrying`）、删除。**列表页不提供清除日志**，清除日志在详情页操作；
   - 运行中订单每 5 秒自动刷新列表。
4. **订单详情**：
   - 展示账号、状态、课程进度、配置、失败课程数、所有课程进度明细；
   - 运行中每 3 秒轮询订单进度；
   - **实时日志**：SSE 连接 `/api/orders/{id}/logs/stream`，日志行追加显示；
   - **视频进度条**：日志终端底部固定一条进度行 `时间 + INFO + [学习] 章节 + el-progress + 当前秒/总秒s 百分比%`，随 SSE 的 `progress` 事件原地刷新，不写入日志表；切换视频时从新视频起点重新开始，整门课完成后保留不隐藏；
   - 提供重试/补刷、停止/取消、删除订单、**清除日志**按钮（仅详情页）。
5. **系统配置页**：展示订单模型、并发策略、上报间隔、考核要求、管理员与并发上限说明。

---

## 核心机制

### 订单状态

| 状态 | 含义 | 备注示例 |
|---|---|---|
| `pending` | 等待调度 | 等待调度 |
| `retrying` | 已补刷、排队中 | 补刷排队中 |
| `running` | 正在学习 | 正在学习《当前章节》 |
| `completed` | 全部课程完成 | 全部课程已完成 |
| `failed` | 部分课程完成但存在失败，或执行抛异常 | 部分课程失败，已停止 / 账号密码错误 / 登录失败次数过多，需短信验证码登录 / 非项目学员，无权限 / 登录响应异常（缺少 redirect_uri） / 未找到所属培训项目 / 订单执行异常（具体见日志） |
| `abnormal` | 无课程完成 | 全部课程失败 |
| `cancelled` | 用户取消/停止 | 已取消（用户停止） |

- 调度器为每个订单创建独立 `asyncio.Task` 并发执行；同一账号同时只允许一个订单运行（平台单学习槽位，多会话会互相踢线/触发 3003）。
- 服务重启时，残留的 `running` 订单会被自动重置为 `pending` 并重新排队。
- 取消正在运行的订单通过取消 asyncio Task + 管道轮询取消标志实现。

### 账号级项目/学习段/类别动态解析（`backend/services/project_ctx.py`）

登录获取 `u-token` 和 `memId` 后依次调用：

1. `GET https://www.ttcdw.com.cn/api/org/mem/v1/jx/project?u-token=...` → `projectId`、`classId`（校验 `success` 与 `jxStudent`）；
2. `GET /p/uc/services/member/project/myClassroom/listSegment?pageSize=7&pageNum=1&projectId=..&classId=..` → 取 `data[0].id` 作为 `segmentId`、`name` 作为学习段名；
3. `GET .../member/project/myClassroom/segmentData/{projectId}/segment/{segmentId}` → `itemList` 作为类别来源；
4. 课程类别 = `itemList` 中 `type == "2"` 的条目（如人工智能课/其他通识课/专业课；`type=5` 的「研修总结」被跳过）；目标学时 = `assessNumTimes / convertNum × convertHour`；
5. 生成项目页面 Referer：`https://www.ttcdw.cn/p/uc/myClassroom/{projectId}/center/{classId}?orgId=...`。

解析失败时抛出带平台原文的 `未找到所属培训项目：<原始响应>`，订单备注归类为「未找到所属培训项目」。多项目/多学习段时当前取返回的第一项。

### 学时与自动选课（`backend/services/jx_pipeline.py`）

- 学时口径：`duration(秒) / 2700`（45 分钟 = 1 学时）。
- `fill_hours`：先查已选课程接口累加 `duration`；若 `已选学时 ≥ 目标学时` 直接记录「学时已达标，跳过补选」并返回；否则分页拉取可选课程池，排除已选与 0 时长课程后随机挑选，使累计落入选区 `[目标, 目标+1)`，再提交补选。
- 说明：当前逻辑在「学时已达标」时仅跳过补选，随后仍会进入 `study_category` 遍历该类别下全部已选课程并依次学习。

### 学习管道与进度上报

- 对每门已选课程拉取 `course/public/course/lesson/{courseId}`，跳过已完成视频（`progress ≥ 1.0` 或 `studyProgress ≥ duration`）。
- 进入每个未完成视频前执行「进入课程」初始化序列，避免学习槽位 3003：

  1. `GET course/public/course/entrance/{courseId}`
  2. `GET org/member/study/project/course/param?projectId&courseId`
  3. `GET course/public/course/lesson/{courseId}`
  4. `GET member/study/restriction/period?projectId`
  5. `POST org/mem/coursewareMemTime/addCoursewareMemTime`（`opType=1, videoId=-1, memberId, opTime` 毫秒）
  6. `POST course/public/course/course_hits/{courseId}`（`visitType=1&schemaType=1`）

- 之后上报 `studyBegin`，循环执行：睡 `62s` → 进度加 `60s` → 上报 `study`；结束后上报 `studyEnd`。服务端按请求真实到达间隔校验，间隔不足的上报不计时（抓包实测瞬时连发返回 `progress:-1`）。
- 课程级错误处理：学习槽位被其他会话占用（`resultCode 3003`）连续重试 3 次后跳过该课程并标记失败；网络超时重试 3 次后跳过该课程；单课程失败不影响其他课程。
- 每个视频开始与每次上报都会调用 `on_course` 回写 `order_courses`：`current_chapter`、`current_second`、`current_duration`、`current_percent`，并同步把 `orders.remark` 更新为 `正在学习《章节》`。

### 订单备注（`backend/services/remark.py`）

备注由程序自动生成、随订单状态联动：

- 在状态写入处同步写 `orders.remark`：新建/重启重置、取消、补刷、开始执行、执行异常（按关键字归类）、终态汇总；
- 失败原文关键字归类（按顺序匹配）：`未找到所属培训项目` → 未找到所属培训项目；`用户名或密码错误` → 账号密码错误；`短信验证码登录` → 登录失败次数过多，需短信验证码登录；`不是该项目下学员` 或 `没有权限` → 非项目学员，无权限；`redirect_uri` → 登录响应异常（缺少 redirect_uri）；其余 → 订单执行异常（具体见日志）；
- 历史订单 `remark` 为空时，启动迁移按日志/课程状态回填：`failed` 取本轮最后一条 ERROR 日志归类，`running` 取运行中课程当前章节，其余按状态文案回填；幂等。

### 实时日志与单条视频进度条（SSE）

- 接口：`GET /api/orders/{order_id}/logs/stream?token=<web_token>`（`EventSource` 无法自定义 Header，故令牌经 query 传递并校验有效期）。
- 事件类型：
  - **默认事件**（日志行追加）：`data: {"level","message","course_id","created_at"}`；
  - **进度事件**（不写 `order_logs`）：`event: progress`，`data: {"course_id","chapter","second","duration","percent"}`；
  - **结束**：`data: {"done": true}`。
- 后端每 0.5 秒轮询：优先取 `status='running'` 且 `current_duration>0` 的课程；没有则取最后完成且有秒数的课程（保证课程/整单完成后不隐藏）；快照变化才推送，连接建立时先推一次当前快照，结束前推送最终帧。
- 前端在日志终端底部用 `el-progress`（`stroke-width=10`、`show-text=false`、宽度 140px）渲染单条进度行，SSE `progress` 事件到达时原地更新；页面刷新或已完成订单重新打开时，由 `order.courses` 的 `current_chapter / current_second / current_duration / current_percent` 还原最后一行；旧订单无秒数数据时不显示进度行。
- 日志只追加写入 `order_logs`，清除日志不影响进度行；订单列表已移除「清日志」入口，仅详情页可清除。

### 数据表

| 表 | 主要字段 |
|---|---|
| `orders` | `id`、`account`、`password`（SM4 密文）、`status`、`total_courses`、`done_courses`、`failed_courses`、`proxy_addr`、`task_type`、`enable_quiz`、`video_speed`、`report_rate`、`remark`、`created_at`、`updated_at` |
| `order_courses` | `id`、`order_id`、`course_id`、`class_id`（课程类别 itemId）、`course_name`、`teacher_name`、`cpi`、`category_name`、`status`、`video_done`、`video_total`、`quiz_done`、`quiz_total`、`current_chapter`、`total_points`、`done_points`、`current_percent`、`current_second`、`current_duration`、`error_msg`、`started_at`、`finished_at` |
| `order_logs` | `id`、`order_id`、`course_id`、`level`（INFO/WARN/ERROR）、`message`、`created_at` |

---

## API 接口

除特别说明外，业务接口均需请求头 `Authorization: Bearer <token>`。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查（无需鉴权） |
| POST | `/api/login` | 管理员登录，返回 `access_token`（无需鉴权） |
| GET | `/api/status` | 服务状态（无需鉴权） |
| POST | `/api/orders/verify-account` | 验证账号密码并动态解析项目，返回项目 ID 与学习段名 |
| POST | `/api/orders/query-courses` | 按账号动态解析项目后查询各类别已选课程及视频完成数 |
| POST | `/api/orders/query-progress` | 查询指定课程的视频完成进度 |
| POST | `/api/orders/submit` | 提交订单（同账号密码去重；`courses` 留空表示全类别自动处理） |
| GET | `/api/orders/list` | 订单分页列表，支持 `page/page_size/status/account/order_id/course_name/date_from/date_to` |
| GET | `/api/orders/{id}` | 订单详情（含课程进度明细与进度秒数） |
| POST | `/api/orders/{id}/cancel` | 停止运行中的订单；未开始订单置为 `cancelled` |
| POST | `/api/orders/{id}/retry` | 补刷：重置进度并重新排队 |
| DELETE | `/api/orders/{id}` | 物理删除订单及其课程、日志 |
| GET | `/api/orders/{id}/logs` | 获取最近 `limit` 条日志（默认 100） |
| DELETE | `/api/orders/{id}/logs` | 清除该订单全部日志（详情页调用） |
| GET | `/api/orders/{id}/logs/stream` | SSE 实时日志 + `event: progress` 进度事件（`?token=` 鉴权） |

---

## 安全与仓库约定

- `.gitignore` 已排除：`data/`（含账号与密文密码数据库）、`frontend/node_modules/`、`__pycache__/`、`.workbuddy/`、大体积抓包 `curl/解决非项目学院+关闭tab.txt` 等。
- 请勿将真实账号密码、Cookie、抓包文件、数据库文件提交到公开仓库；`login.py` 中 `DEFAULTS` 属登录静态参数，公开部署前请核对并替换为自己的配置。
- 订单密码在库中以 SM4 密文保存，执行时运行时解密；Web 接口返回订单时 `password` 字段始终为空字符串。
- Web 管理员默认口令为 `admin / admin123`，公网部署前务必通过环境变量修改。
- 令牌为内存态，服务重启后所有登录令牌失效，需要重新登录。

---

## 旧版独立脚本

仓库根目录仍保留早期抓包阶段编写的独立脚本，供参考，**不属于后端执行链**：

| 文件 | 用途 |
|---|---|
| `login.py` | 平台 SM4 加密登录流程与默认配置（后端也复用其 `load_config` / `encrypt_password`） |
| `auto_select.py` | 旧版独立自动选课 CLI（含旧项目常量，后端已改为动态解析，不再使用其常量） |
| `course_query.py` | 旧版独立课程查询 CLI（旧项目常量） |
| `study_video.py` | 旧版独立自动学习 CLI（旧项目常量） |
| `page0.html` / `page1.html` | 早期页面参考 |
| `curl/` | 平台接口抓包记录（部分已提交，大抓包已忽略） |

---

## 常见问题

- **修改前端后页面没变化**：后端托管 `frontend/dist`，需在 `frontend` 下执行 `npm run build`。
- **提示「未找到所属培训项目」**：账号不在任何培训项目或平台接口返回异常，详情页日志会记录平台原始响应。
- **订单出现 3003 被跳过**：平台同一账号同一时间只允许一门课程计时，其他会话/多标签页占用槽位会导致 3003，程序会重试后跳过该课程，可稍后补刷。
- **视频进度条不出现**：需重启后端加载新代码；进度秒数字段需视频开始上报一次后才有值；旧订单无秒数数据时不显示。
- **端口 8867 被占用**：`start.bat` 会自动结束占用进程；手动启动请更换 `--port` 或停止旧进程。
- **数据库位置与备份**：默认 `data/jx_orders.db`；迁移前会保留备份文件（如 `data/jx_orders.db.bak_*`，已被忽略）。
