# 闲物焕新 · 后端服务（agent_back）

社区旧物互换 + 积分兑换 + AI 智能体平台后端。FastAPI + MySQL（无 ORM）+ 国产大模型（百炼 DashScope）+ 轻量 BM25 RAG。

> 配套前端：用户端 `../agent_front`（端口 5173）、管理端 `../agent_admin_front`（端口 5174）。

---

## 一、环境要求

| 组件 | 版本 | 说明 |
|---|---|---|
| Python | 3.12+ | 项目在 3.12 验证 |
| MySQL | 8.0+ | 数据库名默认 `swap`，字符集 utf8mb4 |
| Node.js | 18+ | 仅前端需要 |

---

## 二、安装依赖

```bash
cd agent_back

# 方式 A：用 uv（推荐，pyproject.toml 已锁定依赖）
uv sync

# 方式 B：用 pip
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt  # Linux/Mac

# 安装中文分词（可选，缺失时 RAG 自动降级 char_ngram 2-gram，不影响启动）
.venv/Scripts/python.exe -m pip install jieba
```

---

## 三、配置环境变量

```bash
cp .env.example .env        # Windows: copy .env.example .env
```

编辑 `.env`，**至少确认以下几项**：

| 变量 | 说明 | 备注 |
|---|---|---|
| `DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME` | MySQL 连接 | 默认 `127.0.0.1:3306` / `root` / `swap` |
| `DASHSCOPE_API_KEY` | 百炼文本模型密钥 | 留空 → 智能体走演示模式（不影响启动）；**`.env.example` 内为占位符，切勿提交真实 Key** |
| `LLM_API_MODEL` | 文本模型 | 当前 `qwen4-max` |
| `RAG_ENABLED` | 轻量检索开关 | 默认 `true` |
| `RAG_SCORE_THRESHOLD` | 检索阈值 | 7 档校准后 `0.50` |
| `RAG_RETRIEVER` | 检索器 | `keyword`（BM25）/ `embedding`（预留未启用） |

> ⚠️ 安全提示：`.env` 已被 `.gitignore` 忽略，**不要**提交到版本库；`.env.example` 中的 `sk-your-key-here` / `<your-*-token>` 均为占位符。

---

## 四、初始化数据库

**无需手动执行 SQL。** 后端启动时 `@app.on_event("startup")` 会自动建表并做幂等迁移（`app/main.py:128` `initialize_schema()` + 15 个 `ensure_*`），包括：

- 业务表（`user`/`item`/`order`/`points_log`/`merchant_*` 等）
- RAG 表 `rag_knowledge_chunk` 与 `ai_log` 的 RAG 列（`ensure_rag_columns()`，`app/main.py:150`）

前提条件：MySQL 中已存在空数据库 `swap`（`CREATE DATABASE swap DEFAULT CHARACTER SET utf8mb4;`），账号有建表权限。

---

## 五、构建 RAG 索引（知识库入库）

知识源在 `data/rag_knowledge_source.json`（24 条平台规则/FAQ）。启动后端前或后均可入库（检索服务每次请求实时读表）：

```bash
# 1) 先 dry-run 预览（不写库）
.venv/Scripts/python.exe scripts/build_rag_index.py --dry-run --full

# 2) 确认无误后真写全量（24 条，幂等 upsert；--full 会删除 JSON 中已不存在的孤儿 key）
.venv/Scripts/python.exe scripts/build_rag_index.py --full

# 增量只处理某一类：
.venv/Scripts/python.exe scripts/build_rag_index.py --category 积分规则
```

入库后 `rag_knowledge_chunk` 应有 24 行。可用检索探测脚本验证：

```bash
.venv/Scripts/python.exe scripts/probe_rag.py        # 输出 24 问 Top-3 命中情况
```

> 阈值校准报告见 `docs/RAG校准报告.md`；答辩素材见 `docs/RAG与幻觉防御-答辩素材.md`。

---

## 六、启动后端

```bash
# 方式 A：一键脚本（Windows，自动杀掉 8000 端口旧进程 + 启动 + 健康检查）
start_backend.bat

# 方式 B：手动
.venv/Scripts/python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

健康检查：`curl http://127.0.0.1:8000/health` → `{"status":"ok"}`；API 文档：`http://127.0.0.1:8000/docs`。

---

## 七、启动前端

```bash
# 用户端（端口 5173，代理到后端 8000）
cd ../agent_front
npm install
npm run dev

# 管理端（端口 5174）
cd ../agent_admin_front
npm install
npm run dev
```

- 用户端：http://localhost:5173
- 管理端：http://localhost:5174

---

## 八、运行测试

```bash
cd agent_back
.venv/Scripts/python.exe -m pytest -q --basetemp=.pytest_tmp -p no:cacheprovider
# → 594 passed（2026-12-05 全量回归）
```

---

## 九、常见降级行为（演示时可如实说明）

- 未配 `DASHSCOPE_API_KEY` → 智能体返回演示模式提示，不崩溃（RAG 检索层仍工作）。
- RAG 未命中/超时 → 自动回退 `sys_config` 实时规则 + 固定 FAQ，对话不中断。
- 未装 jieba → BM25 分词自动降级 char_ngram 2-gram。
- 未配高德 Web Key → 地址→坐标接口返回 501，其余功能不受影响。

---

## 十、目录结构速览

```
agent_back/
├── app/
│   ├── main.py              # FastAPI 入口 + startup 幂等迁移
│   ├── api/v1/              # 用户端 API（含 ai.py 对话 + ai_log RAG 追踪）
│   ├── routers/admin/       # 管理端 API
│   ├── services/            # 业务逻辑（agent.py / rag_service.py / rag_chunker.py ...）
│   ├── agents/prompts/      # 智能体提示词（平台概览/积分规则/数值纪律在 agent.py）
│   ├── core/config.py       # pydantic-settings 配置（含 rag_* 14 项）
│   └── db/pool.py           # 连接池 + 幂等迁移
├── data/rag_knowledge_source.json  # RAG 知识源（24 条）
├── docs/                    # RAG校准报告 / 答辩素材
├── scripts/                 # build_rag_index.py / probe_rag.py / calibrate_rag.py
├── sql/                     # rag_knowledge_chunk.sql / ai_log.sql
├── tests/                   # 594 个测试
├── .env.example             # 配置模板（无真实密钥）
└── start_backend.bat        # Windows 一键启动
```

---

## 十一、桌面 exe（PyInstaller）与配置安全

项目可用 PyInstaller 打成单文件 `dist/启动软件.exe`（详见 `../docs/PyInstaller打包指南.md`）。

> ⚠️ **安全说明**：由于 `.env` 含数据库密码、DashScope API Key、JWT 密钥等真实凭据，
> **本 exe 未内置 `.env`**，打包产物只包含无真实密钥的 `.env.example` 模板。
> 评委/使用者双击时若 exe 同目录没有 `.env`，启动器会弹出「未找到配置」友好提示并退出，
> 不会闪退、也不会泄露任何密码。

如需运行，请把配置好的 `.env` 放到 **exe 同一目录**（与 `启动软件.exe` 同级）：

```bash
# 在 agent_back/ 目录下
cp .env.example ../dist/.env          # Windows: copy .env.example ..\dist\.env
# 再编辑 dist/.env，填入真实 DB_PASSWORD / DASHSCOPE_API_KEY 等
```

> 该文件仅存在于使用者本机，不随 exe 分发，且已被 `.gitignore` 忽略，请勿提交版本库。

### 三个入口（桌面 App + `dist/` 内启动器）

桌面已放置两个带图标的 App（`assets/make_icon.py` 生成的图标，主程序 exe 同样内嵌）：

| 双击桌面 App | 等价命令 | 打开的页面 |
|---|---|---|
| `闲物焕新.exe` | `启动软件.exe` | 用户端首页 `/` |
| `闲物焕新管理端.exe` | `启动软件.exe --page admin` | 管理员工作台（`/admin` → `/`，独立管理端前端） |

桌面 App 是轻量启动器（约 10MB）：优先在自身同目录找 `启动软件.exe`，找不到则回退 `D:/Project/dist`；源码在 `desktop/launcher_user.py` / `launcher_admin.py`，用
`pyinstaller -F -w --icon assets/app.ico --name 闲物焕新 desktop/launcher_user.py` 重新打包。

`dist/` 内另有三个 bat 启动器（含商家端）：

| 双击文件 | 等价命令 | 打开的页面 |
|---|---|---|
| `用户端.bat` | `启动软件.exe` | 用户端首页 `/` |
| `管理端.bat` | `启动软件.exe --page admin` | 管理员工作台 |
| `商家端.bat` | `启动软件.exe --page merchant` | 商家工作台 `/merchant/dashboard` |

也可直接用命令行参数或给 exe 建快捷方式后在「目标」末尾追加 `--page admin`。注意：三个入口共用 `127.0.0.1:8000`，**同一时间只能运行一个**，否则会弹「端口被占用」提示。
