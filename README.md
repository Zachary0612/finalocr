# 启智 · AI 档案数据资产平台

> 面向人社档案、文书归档与批量材料整理场景的**本地化智能档案管理系统**。
> 基于 PaddleOCR 3.x，集成三种识别能力（基础 OCR / 版面解析 / 视觉语言模型），
> 支持多租户权限管理、档案批量导入→OCR→AI 分件→著录字段提取→人工审核→最终放行→归档检索的全流程闭环。

---

## 系统架构

```
┌───────────────────┐       ┌──────────────────────┐       ┌──────────────────────┐
│    Vue 3 前端      │──────▶│  Java 控制面 :8080     │──────▶│  Python AI API :8001  │
│    Vite :3000      │◀──────│  Spring Boot 3.3      │◀──────│  FastAPI + Uvicorn    │
│    TailwindCSS v4  │       │  认证/上传/任务管理     │       │  档案工作流/LLM/QA    │
└───────────────────┘       └──────────┬───────────┘       └──────────┬───────────┘
                                       │ RabbitMQ 4                    │
                                       ▼                               ▼
                              ┌─────────────────┐           ┌──────────────────┐
                              │  Python Worker   │           │  LLM Provider    │
                              │  OCR + 分件计算   │           │  MiniMax / Ollama│
                              │  Prometheus :9108│           │  / vLLM          │
                              └─────────────────┘           └──────────────────┘
```

| 层级 | 职责 |
|------|------|
| **Java 控制面** | 用户认证（注册/审批/登录）、文件上传、RabbitMQ 任务投递、状态同步、MinIO 文件代理、多租户管理 |
| **Python AI API** | 档案工作流编排（LangGraph）、LLM 字段提取、文档边界分析、合并文档导出、批次知识问答、AI 助手、评测 |
| **Python Worker** | PaddleOCR 3.x 执行、Vision LLM、规则引擎、Prometheus 指标采集、自动重连 |
| **前端** | Vue 3 + Composition API + TailwindCSS v4 + Vite 6，按角色裁剪的完整工作台 |

详细拆分说明见 [`docs/control-plane-compute-plane.md`](./docs/control-plane-compute-plane.md)。

---

## 技术栈

| 组件 | 技术 | 版本 |
|------|------|------|
| OCR 引擎 | PaddleOCR + PaddleX | 3.x / 3.4+ |
| 视觉语言模型 | PaddleOCR-VL-1.5 / 百度 AI Cloud API | — |
| 版面分析 | PP-StructureV3（17 类版面检测 + 表格识别） | — |
| LLM 智能提取 | MiniMax-M2.7（OpenAI 兼容接口，可切换 Ollama / vLLM） | — |
| 工作流 | LangGraph（含 checkpoint-postgres / checkpoint-redis） | ≥1.1.6 |
| 控制面 | Java 17 + Spring Boot 3.3.4 + Spring AMQP + JPA | — |
| AI API | Python 3.13 + FastAPI + Uvicorn | ≥0.115 |
| 数据库 | PostgreSQL 17（Docker） | asyncpg |
| 缓存 | Redis 7 Alpine（Docker） | redis-py ≥5.0 |
| 消息队列 | RabbitMQ 4 Management（Docker） | aio-pika / kombu |
| 对象存储 | MinIO latest（Docker，S3 兼容） | — |
| 前端框架 | Vue 3.5 + Vue Router 4.5 + Pinia 2.3 | — |
| 前端构建 | Vite 6 + TailwindCSS 4 | — |
| 前端组件 | Lucide Vue Next（图标）、Chart.js + vue-chartjs（图表）、pdfjs-dist（PDF 预览）、marked（Markdown） | — |
| Excel | openpyxl（写）+ xlrd 1.2（读旧 .xls） | — |
| PDF | PyMuPDF (fitz) | ≥1.24 |
| 监控 | prometheus-client | ≥0.21 |

---

## 核心功能

### 档案全流程

| 阶段 | 功能 | 说明 |
|------|------|------|
| **导入** | 批量文件上传 / 服务器路径扫描 | 支持图片（JPG/PNG/TIFF）和 PDF，MinIO 持久化存储 |
| **OCR** | 三模型识别 | VL（视觉语言模型）/ Layout（版面解析）/ Basic OCR，前端可切换 |
| **分件** | 智能文档边界分析 | 多页自动分组为逻辑"件"，规则引擎 + LLM 同文档判断 |
| **著录** | LLM 字段提取 | 自动提取档号/文号/责任者/题名/日期/页数/密级/备注 + 自定义字段 |
| **审核** | 分件审核 / 著录审核 / 放行审核 | HITL 人机协同，置信度阈值自动触发 |
| **放行** | 最终确认 & 归档 | 租户管理员放行后生成最终版本，写入归档库 |
| **检索** | 全文语义检索 | PostgreSQL tsvector 全文索引 + 高亮片段 |
| **导出** | Excel 归档目录 / 分组 PDF | 动态列头支持自定义字段 |

### 平台能力

| 功能 | 说明 |
|------|------|
| **多租户** | 机构隔离，每个租户独立数据、用户、配额 |
| **四级角色** | 公司管理员 → 租户管理员 → 著录者（operator）→ 检索者（searcher） |
| **注册审批** | 新用户注册需管理员审核通过后方可登录 |
| **批次知识问答** | 基于批次材料的证据可追溯 QA（RAG） |
| **AI 助手** | 跨批次的智能对话助手 |
| **规则配置** | 编号规则、保管期限、著录字段、审核阈值等可配置 |
| **返工管理** | 检索者发现问题可提交返工，管理员受理后重新进入工作流 |
| **审计日志** | 关键操作不可变审计记录 |
| **版面解析** | 17 类版面检测，表格转 HTML 还原行列 |
| **Redis 缓存** | 多级缓存（任务/列表/搜索），Redis 不可用时自动降级 |
| **Prometheus 指标** | Worker 暴露 :9108 端口供 Prometheus 抓取 |

---

## 项目结构

```
D:\OCR_WEB\ocr\
├── .env                               # 本地环境变量（git 忽略）
├── .env.example                       # 环境变量模板（172 行，分组注释）
├── compose.middleware.yaml            # Docker 中间件（PG 17/RabbitMQ 4/Redis 7/MinIO）
├── requirements.txt                   # Python 依赖（38 个包）
│
├── app/                               # ── Python 后端 ──
│   ├── main_ai.py                     # AI API 入口（FastAPI :8001）
│   ├── main_worker.py                 # Worker 入口（RabbitMQ 消费 + Prometheus :9108）
│   ├── config.py                      # 环境变量加载 & 路径配置
│   ├── api/                           # REST 路由层
│   │   ├── archive_workflow.py        #   档案工作流 API（批次 CRUD/工作流/审核/放行/检索）
│   │   ├── ai_batches.py             #   AI 批次路由（LLM 提取/合并/导出）
│   │   ├── ai_assistant.py           #   AI 助手对话
│   │   ├── tasks.py                  #   OCR 任务 CRUD
│   │   ├── qa.py                     #   批次知识问答
│   │   └── evaluation.py             #   评测
│   ├── application/workflows/         # 业务编排层（LangGraph 工作流）
│   ├── domains/                       # 领域服务层（DDD 风格）
│   ├── services/                      # 基础服务层
│   │   ├── archive_workflow.py        #   档案工作流核心（分件/排序/编号/LLM补全/持久化）
│   │   ├── archive_service.py         #   归档记录持久化 & Excel 导出
│   │   ├── batch_merge_extraction_service.py  # 合并文档分组 + LLM 提取
│   │   ├── llm_field_extraction_service.py    # LLM 字段提取（prompt/解析/合并）
│   │   ├── batch_qa_service.py        #   批次知识问答（RAG）
│   │   ├── ai_assistant_service.py    #   AI 助手服务
│   │   ├── document_boundary_engine.py#   文档边界分析引擎
│   │   ├── excel_export.py            #   Excel 读写（动态列头）
│   │   └── ocr_service.py             #   OCR 业务逻辑
│   ├── core/                          # 基础设施（OCR 引擎初始化/Redis 缓存/认证中间件）
│   ├── db/                            # 数据库
│   │   ├── database.py                #   AsyncSession + 自动 DDL migration
│   │   └── models.py                  #   SQLAlchemy 2.0 ORM（25+ 实体模型）
│   ├── infrastructure/                # 基础设施
│   │   ├── queue/                     #   RabbitMQ 消费者（OCR命令/档案工作流）
│   │   └── metrics/                   #   Prometheus 指标服务器
│   ├── schemas/                       # Pydantic 请求/响应模型
│   └── studio/                        # LangGraph Studio 集成
│
├── java-control-plane/                # ── Java 控制面 ──
│   ├── pom.xml                        # Maven 配置（Spring Boot 3.3.4）
│   └── src/main/java/com/ocrweb/controlplane/
│       ├── ControlPlaneApplication.java
│       ├── auth/                      #   认证（注册/审批/登录/Session）
│       ├── archive/                   #   档案同步 & 内部 API
│       ├── task/                      #   任务管理 & AI 代理转发
│       ├── tenant/                    #   多租户管理
│       ├── config/                    #   Spring 配置（CORS/RabbitMQ/MinIO）
│       ├── dev/                       #   开发仪表盘（2FA 保护）
│       └── health/                    #   健康检查
│
├── frontend/                          # ── Vue 3 前端 ──
│   ├── package.json                   # 依赖（Vue 3.5 / Vite 6 / TailwindCSS 4）
│   ├── vite.config.js                 # 开发代理（控制面 :8080 / AI API :8001）
│   └── src/
│       ├── router.js                  #   路由 + 角色守卫
│       ├── utils/authz.js             #   权限判断（四级角色）
│       ├── layouts/AppShell.vue       #   主布局（角色感知侧边栏）
│       ├── features/                  #   页面模块
│       │   ├── auth/                  #     登录 / 注册 / 审批
│       │   ├── dashboard/             #     租户工作台 / 系统管理仪表盘
│       │   ├── batches/               #     批次列表 / 批次详情（含导入向导）
│       │   ├── tasks/                 #     任务列表
│       │   ├── review/                #     审核工作台 / 分件审核 / 著录审核
│       │   ├── release/               #     放行管理 / 放行控制台
│       │   ├── rework/                #     返工管理
│       │   ├── archives/              #     归档列表 / 归档详情
│       │   ├── ai/                    #     AI 助手
│       │   ├── config/                #     组织与用户 / 规则配置
│       │   ├── audit/                 #     审计日志
│       │   └── profile/               #     个人资料
│       ├── api/                       #   API 封装（axios）
│       ├── composables/               #   组合式函数
│       └── shared/                    #   公共组件 & 工具
│
├── scripts/                           # 运维 / 工具脚本
│   ├── selfcheck-local.ps1            #   本地环境自检
│   ├── dev-middleware.ps1             #   开发中间件管理
│   ├── start_langgraph_studio.ps1     #   LangGraph Studio 启动
│   └── prefetch_models.py             #   模型预下载
│
└── docs/                              # 设计文档
    ├── control-plane-compute-plane.md
    ├── docker-middleware.md
    ├── langgraph-flow.md
    ├── service-split.md
    └── archive-automation-plan.md
```

---

## 权限模型

系统采用**多租户 + 四级角色**设计：

| 角色 | 标识 | 权限范围 |
|------|------|----------|
| **公司管理员** | `is_admin=true` | 全平台：租户管理、用户管理、规则配置、系统审计、档案检索 |
| **租户管理员** | `role=tenant_admin` | 本租户：批次管理、任务分配、审核、放行、返工、导出、检索 |
| **著录者** | `capabilities=operator` | 本租户：批次导入、OCR 任务、分件审核、著录审核 |
| **检索者** | `capabilities=searcher` | 本租户：档案检索、全文搜索、返工提报 |

- 新用户通过注册页申请，选择**单一岗位**（著录者或检索者），需管理员审批后激活
- 管理员账号不可自行注册，由系统初始化或上级管理员创建

---

## 快速启动

### 前置条件

| 依赖 | 版本要求 | 说明 |
|------|----------|------|
| Docker Desktop | 最新版 | 运行 PostgreSQL、RabbitMQ、Redis、MinIO |
| Python | 3.13+ | AI API + Worker |
| Java JDK | 17+ | 控制面（pom.xml 配置 java.version=17） |
| Node.js | 18+ | 前端开发服务器 |
| Maven | 3.9+ | 编译 Java 控制面 |

### 第 1 步：配置环境变量

```powershell
cd D:\OCR_WEB\ocr
copy .env.example .env
```

**必须配置的关键项：**

| 变量 | 说明 |
|------|------|
| `POSTGRES_PASSWORD` | PostgreSQL 密码（默认 `123456`） |
| `LLM_API_KEY` | LLM 服务密钥（MiniMax / Ollama 留空） |
| `LLM_BASE_URL` | LLM API 地址（默认 MiniMax） |
| `BAIDU_API_KEY` / `BAIDU_SECRET_KEY` | 百度 AI Cloud（VL 模式需要） |
| `AUTH_SECRET` | 认证签名密钥（务必修改） |
| `CONTROL_PLANE_INTERNAL_TOKEN` | 内部通信令牌（务必修改） |

> `.env` 文件按分组整理（MQ / OCR / Auth / LLM / Storage 等），详见文件内注释。**不要提交到 Git**。

### 第 2 步：启动 Docker 中间件

```powershell
cd D:\OCR_WEB\ocr
docker compose -f compose.middleware.yaml up -d
```

首次运行需初始化 MinIO bucket：
```powershell
docker compose -f compose.middleware.yaml --profile setup run --rm minio-init
```

验证：`docker ps` 应看到 4 个容器：

| 容器 | 端口 |
|------|------|
| `ocr-postgres` | 5432 |
| `ocr-rabbitmq` | 5672 / 15672（管理界面） |
| `ocr-redis` | 6379 |
| `ocr-minio` | 9000 / 9001（控制台） |

### 第 3 步：安装 Python 依赖

```powershell
cd D:\OCR_WEB\ocr
pip install -r requirements.txt
```

> GPU 版 PaddlePaddle 需手动安装对应 CUDA 版本的 wheel，参考 [PaddlePaddle 官方文档](https://www.paddlepaddle.org.cn/)。

### 第 4 步：编译 & 启动 Java 控制面（:8080）

```powershell
cd D:\OCR_WEB\ocr\java-control-plane

# 首次编译（后续代码不变时可跳过）
mvn package -DskipTests -q

# 启动
java -jar target\java-control-plane-0.0.1-SNAPSHOT.jar
```

验证：http://localhost:8080/api/health

### 第 5 步：启动 Python AI API（:8001）

```powershell
cd D:\OCR_WEB\ocr
python -m app.main_ai
```

验证：http://localhost:8001/api/health

> AI API 启动时会自动执行数据库 DDL migration（`_run_schema_migrations`），无需手动建表。

### 第 6 步：启动 Python Worker

**不启动 Worker，上传的文件会永远卡在"处理中"。**

```powershell
cd D:\OCR_WEB\ocr
python -m app.main_worker
```

Worker 内含两个消费者线程：
- **OCR 命令消费者** — 监听 `ocr.task.command.queue`，执行 OCR 识别
- **档案工作流消费者** — 监听档案工作流队列，执行分件/排序/编号/LLM 补全

验证：`docker exec ocr-rabbitmq rabbitmqctl list_queues name messages consumers`
→ `ocr.task.command.queue` 的 consumers 应 ≥ 1。

### 第 7 步：安装前端依赖 & 启动（:3000）

```powershell
cd D:\OCR_WEB\ocr\frontend

# 首次安装依赖
npm install

# 启动开发服务器
npm run dev
```

访问：http://localhost:3000

> Vite 开发代理已配置：`/api/archive`、`/api/ai`、`/api/admin` → AI API :8001，其余 → 控制面 :8080。

---

## 服务端口汇总

| 服务 | 端口 | 说明 |
|------|------|------|
| 前端 Vite | 3000 | 开发服务器，自动代理 API 请求 |
| Java 控制面 | 8080 | 认证网关、文件上传、任务管理、RabbitMQ 投递 |
| Python AI API | 8001 | 档案工作流、LLM 提取、QA、AI 助手 |
| PostgreSQL | 5432 | 主数据库（25+ 表） |
| RabbitMQ | 5672 / 15672 | 消息队列 / 管理界面（默认 `ocr_admin`/`ocr_password123`） |
| Redis | 6379 | 缓存（多级降级） |
| MinIO | 9000 / 9001 | S3 兼容对象存储 / Web 控制台（默认 `admin`/`admin123456`） |
| Worker Metrics | 9108 | Prometheus 指标端点 |

---

## 数据库模型概览

系统使用 PostgreSQL，通过 SQLAlchemy 2.0 (Mapped) 定义，启动时自动迁移（DDL `ADD COLUMN IF NOT EXISTS`）。

### 核心表

| 表 | 说明 |
|------|------|
| `tenants` | 租户/机构 |
| `app_users` | 用户（含角色、岗位能力、租户归属） |
| `user_quotas` | 操作员导入配额 |
| `batch_records` | 批次/卷宗（含工作流状态、自定义字段配置） |
| `page_records` | 页面级对象（OCR 结果、版面分析、感知特征） |
| `doc_units` | 件实体（跨版本稳定身份） |
| `doc_versions` | 件版本快照（draft/final/rework） |
| `archive_records` | 归档记录（著录字段 + 自定义扩展字段） |
| `ocr_tasks` | OCR 识别任务 |

### 工作流 & 审核表

| 表 | 说明 |
|------|------|
| `workflow_runs` | 工作流执行记录 |
| `workflow_checkpoints` | 工作流检查点（故障恢复） |
| `policy_snapshots` | 规则快照（保证同批次规则一致） |
| `review_tasks` | 人工审核任务（分件/著录/放行） |
| `review_action_logs` | 审核操作日志 |
| `rework_tasks` | 返工任务 |

### 分析 & 辅助表

| 表 | 说明 |
|------|------|
| `batch_boundary_decisions` | 文档边界决策 |
| `batch_document_groups` | 文档分组结果 |
| `batch_page_sequences` | 页面序列 |
| `batch_qa_records` / `batch_qa_feedback` | 知识问答记录 & 反馈 |
| `batch_truth_*` / `batch_boundary_truth_*` | 标注真值（评测用） |
| `source_files` | 源文件登记 |
| `artifact_files` | 产物文件（PDF/Excel/预览图） |
| `operation_logs` / `audit_logs` | 操作日志 / 审计日志 |
| `batch_assignments` | 批次分配记录 |

---

## LLM 配置

系统通过 OpenAI 兼容接口调用 LLM，支持多种 Provider：

```env
# MiniMax（默认）
LLM_BASE_URL=https://api.minimaxi.com/v1
LLM_API_KEY=sk-xxx
LLM_MODEL=MiniMax-M2.7

# Ollama 本地部署
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=
LLM_MODEL=qwen2.5:14b

# vLLM 本地部署
LLM_BASE_URL=http://localhost:8000/v1
LLM_API_KEY=token-abc123
LLM_MODEL=Qwen/Qwen2.5-14B-Instruct
```

切换 Provider 只需修改 `.env` 中的 `LLM_*` 变量，无需改代码。

---

## 使用流程

### 管理员初始化
1. 系统启动后，使用预设管理员账号登录
2. 在「组织与用户」中创建租户、审批注册用户

### 档案处理全流程
1. **登录** → 著录者/租户管理员进入工作台
2. **创建批次** → 选择文件上传或输入服务器路径扫描
3. **等待 OCR** → Worker 自动消费队列，完成识别
4. **分件审核** → 系统自动分件，低置信度的触发人工审核
5. **著录审核** → LLM 自动提取字段，冲突项人工核对
6. **最终放行** → 管理员确认后生成最终版本
7. **归档检索** → 检索者可全文搜索、查看详情、提报返工
8. **导出** → 下载归档 Excel 目录（支持自定义字段列）

---

## 常见问题

| 问题 | 解决方案 |
|------|----------|
| 任务卡在"处理中" | 检查 Worker 是否启动：`docker exec ocr-rabbitmq rabbitmqctl list_queues` |
| LLM 字段提取 503 | 检查 `.env` 中 `LLM_API_KEY` 和 `LLM_BASE_URL` 是否正确 |
| 前端 404 / 连接错误 | 确认 Java 控制面 (:8080) 和 AI API (:8001) 都在运行 |
| 注册后无法登录 | 需管理员在「组织与用户」中审批通过 |
| 中文路径无法读取 | 已内置 numpy+imdecode 兼容，无需额外处理 |
| 批量识别内存溢出 | 已内置大图自动缩放（>2500px），每任务后 GC + GPU 缓存清理 |
| Worker 启动 ModuleNotFoundError | `pip install -r requirements.txt` |
| Java 控制面编译失败 | 确认 JDK 17+，运行 `mvn package -DskipTests` |
| MinIO bucket 不存在 | 运行 `docker compose -f compose.middleware.yaml --profile setup run --rm minio-init` |
| GPU 未识别 | 安装 GPU 版 PaddlePaddle wheel，在 `.env` 中设置 `OCR_USE_GPU=true` |

---

## 运维脚本

| 脚本 | 说明 |
|------|------|
| `scripts/selfcheck-local.ps1` | 本地环境完整自检（中间件/端口/数据库/模型） |
| `scripts/dev-middleware.ps1` | 开发中间件一键管理 |
| `scripts/prefetch_models.py` | PaddleOCR 模型预下载 |
| `scripts/start_langgraph_studio.ps1` | LangGraph Studio 启动 |
| `scripts/backfill_archive_records.py` | 归档记录回填 |

---

## LangGraph Studio（可选）

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_langgraph_studio.ps1 -NoBrowser
```

- 健康检查：http://127.0.0.1:8123/health/live
- 工作流可视化：http://127.0.0.1:8123/studio/flow

---

## 开发仪表盘（可选）

启用后可访问 `/dev/dashboard`，需 2FA 验证（Google Authenticator）。

```env
DEV_DASHBOARD_ENABLED=true
DEV_DASHBOARD_USERNAME=devadmin
DEV_DASHBOARD_PASSWORD=your-password
DEV_DASHBOARD_2FA_SECRET=your-base32-secret
```

---

## 更多文档

- [控制面 / 计算面拆分说明](./docs/control-plane-compute-plane.md)
- [Docker 中间件说明](./docs/docker-middleware.md)
- [LangGraph 流程图](./docs/langgraph-flow.md)
- [服务拆分说明](./docs/service-split.md)
- [档案自动化方案](./docs/archive-automation-plan.md)
