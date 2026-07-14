# 小红书游戏测评 Agent

全自动 AI Agent，实现小红书游戏测评方向的内容自动生成、自动发帖、自动运维和智能涨粉。

> ⚠️ **合规提示**：本项目仅供技术研究和学习用途。小红书 ToS 禁止自动化操作，实际部署需评估法律风险。

## 架构

```
Dashboard (React) → FastAPI → Celery Workers → LLM / Browser / Crawler
                         ↓
                   PostgreSQL + Redis + ChromaDB
```

### 四大引擎

| 引擎 | 职责 |
|------|------|
| **内容引擎** | 游戏信息采集 → 选题决策 → 内容生成 → 图片生成 → 质量审核 |
| **发布引擎** | 反检测浏览器自动化 → 定时发布 → 账号管理 |
| **互动引擎** | 评论自动回复 → 主动引流互动 |
| **增长引擎** | 数据分析 → 策略优化 → 增长预测 |

## 快速开始

### 环境要求

- Python 3.12+
- Node.js 22+
- Docker & Docker Compose

### 启动基础设施

```bash
# 启动 PostgreSQL + Redis + ChromaDB
docker-compose up -d postgres redis chromadb
```

### 后端

```bash
cd backend
cp .env.example .env
# 编辑 .env 填入 Anthropic API Key
pip install -r requirements.txt
alembic upgrade head
uvicorn src.main:app --reload --port 8000
```

### Celery Worker

```bash
cd backend
celery -A src.core.celery_app worker --loglevel=info -Q content,publish,engage,analytics
```

### 前端 Dashboard

```bash
cd frontend
npm install
npm run dev
```

访问 http://localhost:5173

### 一键启动全部服务

```bash
docker-compose up -d
```

## 项目结构

```
xiaohongshu-agent/
├── backend/
│   ├── src/
│   │   ├── core/         # FastAPI, DB, Celery 配置
│   │   ├── engines/      # 内容/发布/互动/增长引擎
│   │   ├── models/       # SQLAlchemy 数据模型
│   │   ├── api/          # REST API 路由
│   │   ├── workers/      # Celery 异步任务
│   │   └── utils/        # LLM Client, Prompt Manager
│   ├── prompts/          # LLM Prompt 模板
│   └── migrations/       # Alembic 数据库迁移
├── frontend/
│   └── src/
│       ├── components/   # UI 组件
│       ├── pages/        # 7 大功能页面
│       ├── api/          # API 调用层
│       └── store/        # Zustand 状态管理
└── docker-compose.yml
```

## Phase 1 完成清单

- [x] 项目目录结构和 Docker 环境
- [x] 后端核心基础设施 (FastAPI + SQLAlchemy + Celery + Redis)
- [x] 数据库模型设计 (7 张核心表 + 初始迁移)
- [x] LLM Client 封装 (Claude API + OpenAI fallback)
- [x] Prompt 模板 (游戏测评 / 质量审核 / 选题 / 评论回复 / 人设)
- [x] Dashboard 前端骨架 (React + Tailwind + 7 页面 + 路由)

## 下一步 (Phase 2)

- [ ] 游戏信息采集器 (Steam / TapTap / B站 / NGA)
- [ ] LLM 内容生成流水线
- [ ] 人设管理系统完整实现
- [ ] AI 图片生成集成
- [ ] 质量审核器
