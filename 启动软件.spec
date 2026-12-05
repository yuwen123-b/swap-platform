# -*- mode: python ; coding: utf-8 -*-
"""
闲物焕新 · PyInstaller 打包配置（onefile 单文件 exe）

用法：
    cd D:\Project
    agent_back/.venv/Scripts/pyinstaller.exe 启动软件.spec --noconfirm

产物：
    D:\Project\dist\启动软件.exe   ← 这就是可双击的独立 exe
    D:\Project\build\              ← 中间产物，可删
    D:\Project\启动软件.spec       ← 本文件（供重复打包/修改）

设计要点（与 docs/PyInstaller打包指南.md 对应）：
  1. 包内目录结构与源码一致：agent_front/dist、agent_admin_front/dist、
     agent_back/sql、agent_back/.env.example 都放到 _MEIPASS 下同名路径，
     这样启动脚本的 _resource_path() 与 pool.py 的 Path(__file__).parents[2]/"sql"
     在打包后都能正确命中。
  2. 双前端：用户端与管理员端两个 dist 都打包（--page 切换挂载）。
  3. hiddenimports 覆盖运行期动态加载：uvicorn 协议后端、webview 平台、
     pythonnet(clr)、pymysql 加密扩展等。
  4. 【安全】datas 中**不打包 .env**（含数据库密码、DashScope API Key、JWT 密钥），
     只打包无真实凭据的 .env.example 模板。运行时启动器优先读 exe 同目录的 .env；
     未放置时弹"未找到配置"友好提示并退出，绝不把内网凭据写进分发包。
"""
import sys
from PyInstaller.utils.hooks import collect_submodules

# 关键：spec 顶层执行 collect_submodules('app') 时，PyInstaller 尚未把 pathex 注入
# sys.path，若不手动加入 agent_back，collect_submodules 会返回 0 个模块，
# 导致打包后所有路由/服务模块缺失（实测：不加入=0 个，加入=97 个）。
sys.path.insert(0, 'D:/Project/agent_back')

# ============================ 分析入口 ============================
a = Analysis(
    ['启动软件.py'],
    pathex=['D:/Project', 'D:/Project/agent_back'],
    binaries=[],
    datas=[
        # --- 用户端前端（含商家工作台）---
        ('D:/Project/agent_front/dist', 'agent_front/dist'),
        # --- 管理端前端（独立构建）---
        ('D:/Project/agent_admin_front/dist', 'agent_admin_front/dist'),
        # --- 后端 SQL 建表脚本：pool.py 的 SQL_DIR = parents[2]/"sql" 依赖此结构 ---
        ('D:/Project/agent_back/sql', 'agent_back/sql'),
        # --- 配置模板（安全）：只打包 .env.example，绝不打包含真实密码/API Key 的 .env ---
        #     运行时启动器优先读 exe 同目录的 .env；未放置则弹"未找到配置"提示并退出。
        ('D:/Project/agent_back/.env.example', 'agent_back'),
    ],
    hiddenimports=[
        # --- uvicorn / ASGI 运行期动态加载的协议与循环后端 ---
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.http.h11_impl',
        'uvicorn.protocols.http.httptools_impl',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
        'uvicorn.lifespan.off',
        # --- 数据库 ---
        'pymysql', 'pymysql.cursors', 'dbutils', 'dbutils.pooled_db',
        # --- FastAPI / pydantic ---
        'pydantic_settings', 'email_validator',
        # --- pywebview Windows 后端（Edge WebView2 via pythonnet）---
        'webview', 'webview.platforms', 'webview.platforms.winforms',
        'clr',
        # --- 全部后端业务模块（路由/服务在运行时按包路径加载，静态分析可能漏）---
        *collect_submodules('app'),
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 显式排除与本项目无关的重型库，减小体积、避免打包告警
        'matplotlib', 'numpy', 'pandas', 'torch', 'tensorflow',
        'tkinter.test', 'IPython', 'jupyter', 'pytest',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='启动软件',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,                    # UPX 压缩体积；若杀毒误报或压缩失败，改成 False
    upx_exclude=[],
    runtime_tmpdir=None,         # onefile：解压到系统临时目录
    console=False,               # False = 无黑框（等价于 -w / pythonw）
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='D:/Project/assets/app.ico',   # App 图标（assets/make_icon.py 生成），窗口/任务栏/文件均显示
)
