# 闲物焕新 · PyInstaller 单文件 exe 打包指南

> 目标：把后端服务 + 前端页面 + 启动器整合成**一个可双击运行的 exe**，关闭窗口即停止，无需终端、无需 Node。评委机器需要一个 exe 文件 + 同目录的 `.env`（凭据不进包，见第六节）。

---

## 一、打包后的运行形态

```
D:\评委机器\闲物焕新\
    ├── 启动软件.exe        ← 双击即运行
    └── .env                ← 必需：数据库/API 配置；出于安全未内置，缺失时弹"未找到配置"提示
```

双击后：`exe` 在后台静默启动 uvicorn（`127.0.0.1:8000`）→ 前端页面挂载在同一端口 → 弹出 1200×800 原生窗口。关闭窗口 → 后台服务自动优雅停机，不留残余端口。

支持命令行参数（也可写进桌面快捷方式）：

```
启动软件.exe                    # 用户端首页
启动软件.exe --page admin       # 管理员工作台
启动软件.exe --page merchant    # 商家工作台
```

---

## 二、打包前准备

### 2.1 安装依赖

在 `agent_back/.venv` 中执行（Windows Git Bash）：

```bash
cd /d/Project/agent_back
.venv/Scripts/python.exe -m pip install pyinstaller pywebview pythonnet
```

> 若 venv 缺 pip，先执行 `.venv/Scripts/python.exe -m ensurepip --upgrade`。
> Windows 需系统已安装 **Edge WebView2 Runtime**（Win10/11 通常自带）。

### 2.2 确认前端构建产物存在

```bash
cd /d/Project/agent_front && npm run build      # 生成 agent_front/dist
cd /d/Project/agent_admin_front && npm run build # 生成 agent_admin_front/dist
```

spec 会把**两个 dist 都打进 exe**（`--page` 切换挂载）：用户端约 2.1 MB，管理端约 2.8 MB。

### 2.3 确认数据库可用（本机）

打包前先用本机 MySQL 验证后端能正常启动一次，避免把配置错误一起打进包。

---

## 三、执行打包

```bash
cd /d/Project
agent_back/.venv/Scripts/pyinstaller.exe 启动软件.spec --noconfirm --clean
```

- `--clean`：清理缓存，保证用最新代码重新打包。
- 产物：`D:\Project\dist\启动软件.exe`（onefile 单文件）。
- 首次打包因依赖较多，耗时约 2–5 分钟，属正常。

打包完成后可删除 `build/` 和 `启动软件.spec.bak` 等中间文件；**保留 `启动软件.spec`** 以便重复打包。

### 3.1 打包自检（强烈建议）

打包后先跑一次自检模式，确定性地验证资源路径与数据库连通性（不弹窗、不启服务）：

```bash
dist\启动软件.exe --diagnose
```

会在 exe 同目录生成 `打包自检.txt`，内容类似：

```
运行模式: 打包(onefile)
_MEIPASS: C:\Users\xxx\AppData\Local\Temp\_MEIxxxxxx
BACKEND_DIR: ...\_MEIxxxxxx\agent_back | app/main.py 存在: True
SQL_DIR 目标存在: True
目标前端 dist: ...\_MEIxxxxxx\agent_front\dist | index.html 存在: True
admin dist index.html 存在: True
.env 路径: D:\评委机器\闲物焕新\.env | 存在: True（exe 同目录外置配置）
数据库预检: 通过
后端应用导入: 成功 | 路由数: 54
```

只要 `数据库预检: 通过` 且前端 dist / SQL 各项 `存在: True`，就说明打包资源路径全部正确。`.env` 属于 exe 同目录的外置文件；若未放置，此处会显示 `存在: False` 与 `数据库预检: 失败 | 未找到配置`，属预期安全行为。

> 注意：自检报告中 `后端入口可用` 一栏在打包模式下会标注"模块在 PYZ 内，无物理文件属正常"——因为 PyInstaller 把 `app/main.py` 编译进了 PYZ 包，磁盘上确实没有这个 `.py` 文件，但模块能被正常 import（下方"后端应用导入: 成功"即为证明）。这是正常现象，不是故障。

---

## 四、`启动软件.spec` 配置详解

| 配置项 | 值 | 作用 |
|---|---|---|
| `Analysis(pathex)` | `D:/Project` + `D:/Project/agent_back` | 让 PyInstaller 找到 `app` 包 |
| `sys.path.insert(0, 'D:/Project/agent_back')`（spec 顶部） | 关键修复 | `collect_submodules('app')` 在 spec 顶层运行时 PyInstaller 尚未注入 pathex，不手动加入会收集到 **0 个模块**（实测），导致路由全丢 |
| `datas` | 两个前端 dist + `agent_back/sql` + `.env.example`（**不含 `.env`**） | 静态资源随包携带；真实凭据不进分发包 |
| `hiddenimports` | uvicorn 协议后端、pymysql、dbutils、`webview.platforms.winforms`、`clr`、`collect_submodules('app')` | 覆盖运行期动态导入，避免打包后 `ModuleNotFoundError` |
| `excludes` | matplotlib/numpy/pandas/torch 等 | 排除无关重型库，减小体积 |
| `console=False` | 无黑框 | 等价于 `-w`，双击不弹控制台 |
| `upx=True` | UPX 压缩 | 减小体积；若杀毒误报或压缩失败，改为 `False` |

**为什么 datas 的目标路径要与源码结构一致？** 因为代码里有两处路径解析依赖目录结构：

1. 启动脚本 `_resource_path()`：打包时基址切到 `sys._MEIPASS`，拼接 `agent_front/dist`、`agent_admin_front/dist`。
2. `app/db/pool.py`：`SQL_DIR = Path(__file__).resolve().parents[2] / "sql"`，打包后需解析到 `_MEIPASS/agent_back/sql`。

只要 spec 里把资源放到 `_MEIPASS` 下的同名路径，两处都自动命中，无需改业务代码。

---

## 五、`sys._MEIPASS` 路径丢失问题（核心）

### 5.1 问题现象

PyInstaller onefile 打包后，运行时会把所有资源**解压到一个临时目录**（Windows 下形如 `C:\Users\xxx\AppData\Local\Temp\_MEIxxxxxx`），这个目录的路径存在 `sys._MEIPASS`。此时：

- `__file__` 指向临时目录里的 `.pyc`，不再是你的项目目录；
- 任何基于 `Path(__file__).parent` 拼出来的资源路径（前端 dist、SQL、配置）都会**指向不存在的临时位置**；
- 结果就是"打包后双击闪退 / 页面白屏 / 找不到 SQL 文件"。

### 5.2 解决方案（本项目已实现）

**统一入口解析**——`启动软件.py` 中用 `_resource_path()` 收口所有资源路径：

```python
def _is_frozen() -> bool:
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")

def _resource_base() -> Path:
    if _is_frozen():
        return Path(sys._MEIPASS)              # 打包：临时解压目录
    return Path(__file__).resolve().parent     # 源码：脚本所在目录

def _resource_path(rel: str) -> Path:
    return _resource_base() / rel
```

- 源码模式：`_resource_path("agent_front/dist")` → `D:\Project\agent_front\dist`
- 打包模式：`_resource_path("agent_front/dist")` → `_MEIPASS\agent_front\dist`

**配套要求**：spec 的 `datas` 必须用相同相对结构打包（见第四节），否则 `_MEIPASS` 下找不到对应文件。

**特殊处理 `.env`（安全重点）**：配置**不打包进 `_MEIPASS`**，只优先读 **exe 同目录**的 `.env`：

```python
def _env_file_path() -> Path:
    if _is_frozen():
        external = Path(sys.executable).resolve().parent / ".env"
        if external.exists():
            return external
    return BACKEND_DIR / ".env"   # 源码模式用；打包模式下该路径不存在
```

> 打包模式下 `_MEIPASS/agent_back/.env` **不存在**（spec 只打 `.env.example`）。exe 同目录没有 `.env` 时，
> 启动器会弹「未找到配置」友好提示并退出——这是**刻意的安全设计**，避免把数据库密码 / API Key 泄露给分发对象。

**通用口诀**（给组员）：

1. 凡是读文件的路径，一律走 `_resource_path()`，不要直接 `__file__`。
2. 需要用户可修改的文件（配置、数据），放 exe 同目录，用 `sys.executable` 定位。
3. 只读静态资源（dist、sql），随 `datas` 打包，用 `sys._MEIPASS` 定位。

---

## 六、数据库注意事项（评委机器不一定有 MySQL）★

这是打包分发**最容易翻车**的点，务必逐条确认。

### 6.1 硬事实：exe 不内置数据库

本项目后端强依赖 MySQL（35 张表、业务全部走 SQL）。**exe 里没有数据库，也无法内置一个数据库。** 打包解决的是"Python/FastAPI/前端免部署"，不是"数据免部署"。评委机器若完全没有 MySQL，功能（登录、发布、交换、积分、AI 日志）都无法使用。

### 6.2 三种可选方案（按推荐度）

| 方案 | 做法 | 优点 | 缺点 |
|---|---|---|---|
| **A. 本机演示（推荐）** | 答辩用自己电脑，MySQL 已装好，exe 直接连 `127.0.0.1:3306` | 零额外配置，最稳 | 只能用装有 MySQL 的机器 |
| **B. 评委机装 MySQL** | 评委机器安装 MySQL + 导入 `sql/` 建表 + 放 `.env` | 评委机可独立运行 | 需现场装库，耗时 |
| **C. 指向局域网/云库** | `.env` 的 `DB_HOST` 指向可达的 MySQL（如云服务器） | 多机可用 | 需网络，云库有成本 |

### 6.3 友好失败提示（已实现，不闪退）

考虑到评委机器可能无库，启动器在**启动 uvicorn 之前**先做数据库预检（`_probe_database()`，短超时 3 秒），失败时用 `tkinter` 弹出中文图形提示，**不会闪退、不会白屏**：

- 未找到 `.env` → 弹「未找到配置」提示，引导把 `.env` 放到 exe 同目录（exe 不内置凭据）；
- 连接拒绝/超时 → 提示"确认已安装并启动 MySQL，或改 DB_HOST 指向可访问数据库"；
- 账号密码错误（1045）→ 提示检查 `DB_USER/DB_PASSWORD`；
- 库不存在（1049）→ 提示创建库并导入 `sql/` 脚本。

> 为什么不依赖后端 startup 报错？`app/main.py` 的 `startup()` 里 `initialize_schema()` 无 try/except 直接连库。评委机无 MySQL 时后台线程抛异常、端口永不就绪、主线程超时退出——pythonw 下就是"闪退"。所以必须在启动服务**之前**主动探测并拦截。

### 6.4 `.env` 配置模板

把项目 `agent_back/.env.example` 复制为 exe 同目录的 `.env`（Windows：`copy agent_back\.env.example dist\.env`），至少确认以下几项：

```
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=你的密码
DB_NAME=swap
DB_CHARSET=utf8mb4
```

> **安全约定（已落实）**：spec **不再打包 `agent_back/.env`**，只保留 `.env.example` 模板。dist 中的 exe 不含任何真实数据库密码或 API Key；评委/使用者把配置好的 `.env` 放到 exe 同目录即可运行，修改配置**无需重新打包**。exe 同目录未放 `.env` 时会弹「未找到配置」提示，不会闪退、也不会泄露凭据。

---

## 七、常见问题排查

| 现象 | 原因 | 解决 |
|---|---|---|
| 双击后闪退，无任何提示 | 控制台被关掉且 tkinter 也未弹出 | 用 `cmd` 手动运行 `启动软件.exe` 看报错；或检查同目录是否生成"启动失败.txt" |
| 弹出"未找到配置" | exe 同目录缺 `.env`（安全设计：exe 不内置凭据） | 按第 6.4 节把配置好的 `.env` 放到 exe 同目录 |
| 弹出"数据库连接失败" | 评委机无 MySQL 或 `.env` 配置错 | 见第六节；本机演示选方案 A |
| 页面白屏 / 资源 404 | 前端 dist 没打进包或路径不对 | 确认 spec `datas` 含两个 dist，且先 `npm run build` |
| `ModuleNotFoundError: app.xxx` | `collect_submodules('app')` 收集为空 | 确认 spec 顶部有 `sys.path.insert(0, 'D:/Project/agent_back')` |
| 杀毒报毒 | UPX 压缩误报 | spec 中 `upx=True` 改为 `False` 重新打包 |
| exe 体积过大 | 打包了无关重型库 | 确认 `excludes` 生效；勿把 `.venv` 整个打进 datas |
| 端口 8000 被占用 | 旧服务/残留进程占用 | 关闭占用程序；启动器会弹窗提示，不会静默失败 |

---

## 八、验收清单（打包后自检）

- [ ] `dist/启动软件.exe` 已生成
- [ ] `dist\启动软件.exe --diagnose` → `打包自检.txt` 中前端 dist / SQL 各项"存在: True"；先在 exe 同目录放好 `.env` 再验证"数据库预检: 通过"
- [ ] 本机双击 → 弹出窗口、页面正常、能登录
- [ ] `--page admin` 快捷方式 → 打开管理后台
- [ ] `--page merchant` → 打开商家工作台
- [ ] 关闭窗口 → 用 `netstat -ano | findstr :8000` 确认端口已释放
- [ ] exe 同目录**不放** `.env` → 双击 → 弹出「未找到配置」提示（安全验证，不泄露凭据）
- [ ] 把 `.env` 的 `DB_PORT` 改错 → 双击 → 弹出友好"数据库连接失败"提示（不闪退）
- [ ] 换一台**无 MySQL** 的机器双击 → 弹出友好提示（验证第六节兜底）

---

## 附：与桌面端源码运行的关系

本打包方案是 `启动软件.py`（源码运行）的打包版，两者共用同一份启动逻辑：

- 源码运行：`python 启动软件.py --page user`（开发调试，见 `桌面端封装-私有化部署说明.md`）
- 打包运行：双击 `启动软件.exe`（评委演示 / 私有化分发）

改动启动逻辑时只需改 `启动软件.py`，重新执行 spec 打包即可。
