# 智能面试官系统（XSZXInterview）

培训机构场景下的个性化模拟面试系统。

## 技术栈

- 前端：Vue 3 + Vite + Element Plus + Pinia
- 后端：FastAPI + SQLAlchemy + MySQL
- 智能能力：本地 Ollama 大模型（`qwen3.6:27b`）

## 环境准备

### 1. Conda 虚拟环境

```bash
conda activate xszxinterview
cd backend
pip install -r requirements.txt
```

### 2. MySQL

库名：`interview`，账号：`root`，密码：`mysql`（见 `backend/.env`）

### 3. 启动后端

```bash
conda activate xszxinterview
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

首次启动会自动建表，并初始化管理员：

- 账号：`xszxadmin`
- 密码：`xszx`

### 4. 启动前端

```bash
cd frontend
npm install
npm run dev
```

浏览器访问：http://localhost:5173

## 账号规则

| 角色 | 登录名 | 初始密码 |
|------|--------|----------|
| 管理员 | xszxadmin | xszx |
| 讲师 | 用户名（建议 `xszx姓名_编号`） | xszx（首次必须改密） |
| 学员 | 手机号 | 身份证后六位（首次必须改密） |

## 技术文档

见 `docs/面试官技术设计文档.md`
