# -*- coding: utf-8 -*-
"""
闲物焕新 · 桌面端启动器（PyWebView 私有化轻量部署 / PyInstaller 打包版）

本文件同时兼容两种运行方式：
    1. 源码运行：python 启动软件.py [--page user|admin|merchant]
    2. 打包运行：双击 exe（PyInstaller onefile），内部自动从 sys._MEIPASS 读取资源

用法：
    python 启动软件.py                  # 用户端首页 /
    python 启动软件.py --page admin     # 管理员工作台（加载管理端前端）
    python 启动软件.py --page merchant  # 商家工作台（/merchant/dashboard）
    pyinstaller 启动软件.spec           # 打包为单文件 exe（见 docs/PyInstaller打包指南.md）

原理：
    1. 用后台线程静默启动 uvicorn（app.main:app, 127.0.0.1:8000），不开 --reload。
    2. 按 --page 把对应前端 dist 挂载到同一端口（前后端同源，无需跨域）。
    3. 【新增】启动服务前先做数据库连通性预检；失败时弹图形化友好提示，不闪退。
    4. 【新增】所有资源路径经 _resource_path() 解析，兼容打包后的 sys._MEIPASS。
    5. 轮询端口就绪后，用 pywebview 弹出 1200x800 原生窗口加载目标页面。
    6. 窗口关闭 / 程序退出时通知 uvicorn 优雅停机，不留残余端口。
"""
from __future__ import annotations

import argparse
import atexit
import os
import socket
import sys
import threading
import time
from pathlib import Path
from typing import Any

# ============================ 路径解析（源码 / 打包双模式）============================
def _is_frozen() -> bool:
    """是否运行在 PyInstaller 打包环境中。"""
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")


def _resource_base() -> Path:
    """资源根目录：打包时为 PyInstaller 解压目录，源码时为脚本所在目录。"""
    if _is_frozen():
        return Path(sys._MEIPASS)                       # type: ignore[attr-defined]
    return Path(__file__).resolve().parent              # D:\Project


def _resource_path(rel: str) -> Path:
    """把项目内相对路径解析为当前模式下的绝对路径。

    打包后 __file__ 指向临时解压目录 _MEIPASS，直接用 Path(__file__).parent
    会拿到错误位置；统一走本函数，spec 中 datas 的相对结构与源码保持一致，
    因此 agent_front/dist、agent_back/app 等路径在两种模式下都能命中。
    """
    return _resource_base() / rel


# 源码模式：脚本所在目录 D:\Project；打包模式：_MEIPASS（内部已含下列子目录）
BASE_DIR = _resource_base()
BACKEND_DIR = _resource_path("agent_back")
FRONTEND_DIST = _resource_path("agent_front") / "dist"          # 用户端（含商家工作台）
ADMIN_DIST = _resource_path("agent_admin_front") / "dist"       # 管理端（独立前端项目）

# .env 定位策略：打包后优先读 exe 同目录的 .env（评委可改数据库配置而不重打包），
# 否则回退到内置 agent_back/.env。源码模式固定用 agent_back/.env。
def _env_file_path() -> Path:
    if _is_frozen():
        external = Path(sys.executable).resolve().parent / ".env"
        if external.exists():
            return external
    return BACKEND_DIR / ".env"


HOST = "127.0.0.1"
PORT = 8000
BASE_URL = f"http://{HOST}:{PORT}"

# page → (前端 dist 目录, 窗口加载路径, 构建命令提示)
PAGE_CONFIG = {
    "user": (FRONTEND_DIST, "/", "cd agent_front && npm run build"),
    "admin": (ADMIN_DIST, "/admin", "cd agent_admin_front && npm run build"),
    "merchant": (FRONTEND_DIST, "/merchant/dashboard", "cd agent_front && npm run build"),
}
WINDOW_TITLE = "闲物焕新 - 社区智能平台"
WINDOW_WIDTH, WINDOW_HEIGHT = 1200, 800
STARTUP_TIMEOUT = 30.0        # 端口就绪最长等待秒数
POLL_INTERVAL = 0.2
DB_PROBE_TIMEOUT = 3.0        # 数据库预检超时（秒），避免评委机器无库时长时间卡住

_server: Any = None           # uvicorn.Server 实例，供停机使用
_server_thread: threading.Thread | None = None


# ============================ 图形化错误提示 ============================
def _show_error(title: str, message: str) -> None:
    """无黑框（pythonw / -w）模式下弹图形化错误框，保证用户看得见失败原因。

    优先用 tkinter（Python 标准库，不依赖 Edge WebView2，评委机器最稳）；
    tkinter 不可用时写一份「启动失败.txt」到 exe 同目录作为兜底。
    """
    full = f"{message}\n\n程序将退出。请按提示处理后重新双击运行。"
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()                       # 只弹对话框，不显示主窗口
        root.attributes("-topmost", True)     # 置顶，避免被其它窗口遮挡
        messagebox.showerror(title, full)
        root.destroy()
        return
    except Exception:
        pass

    # 兜底：tkinter 不可用时把错误写到 exe 同目录，避免"无声闪退"
    try:
        log_path = (Path(sys.executable).resolve().parent if _is_frozen() else BASE_DIR) / "启动失败.txt"
        log_path.write_text(f"{title}\n{full}\n", encoding="utf-8")
        print(f"[{title}] {full}（详情见 {log_path}）", file=sys.stderr)
    except Exception:
        print(f"[{title}] {full}", file=sys.stderr)


def _show_exception(title: str, exc: BaseException) -> None:
    """把完整 traceback 写到 exe 同目录「启动失败详情.txt」，再弹简短摘要框。

    无黑框运行时弹窗只显示 type(exc).__name__: exc，看不到堆栈；落盘后
    便于把日志发回开发者定位（如本次 PyInstaller 下 uvicorn dictConfig 故障）。
    """
    try:
        import traceback
        out = Path(sys.executable).resolve().parent if _is_frozen() else BASE_DIR
        (out / "启动失败详情.txt").write_text(
            f"{title}\n{type(exc).__name__}: {exc}\n\n"
            + "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
            encoding="utf-8",
        )
    except Exception:
        pass
    _show_error(title, f"{type(exc).__name__}: {exc}")


# ============================ 上传目录解析 ============================
def _resolve_upload_dir() -> str:
    """返回首个"非空"的 uploads 绝对路径（含真实文件才算非空）。

    候选顺序：
      1. 当前工作目录下的 uploads（源码模式 = agent_back/uploads，直接命中）；
      2. 打包模式：exe 同目录 uploads（外置数据目录，便于整体搬移）；
      3. 打包模式回退：源码仓库的 agent_back/uploads（演示机即开发机时保数据连续）。
    都为空时返回候选 1（新环境从零开始积累数据）。
    """
    candidates = [Path.cwd() / "uploads"]
    if _is_frozen():
        candidates.append(Path(sys.executable).resolve().parent / "uploads")
        candidates.append(Path(r"D:/Project/agent_back/uploads"))
    else:
        candidates.append(BACKEND_DIR / "uploads")

    for c in candidates:
        try:
            if c.is_dir() and any(p.is_file() for p in c.rglob("*")):
                return str(c)
        except OSError:
            continue
    return str(candidates[0])


# ============================ 数据库预检 ============================
def _probe_database() -> tuple[bool, str]:
    """启动 uvicorn 前短超时探测 MySQL。

    为什么不依赖 startup 报错：app/main.py 的 startup() 会调用 initialize_schema()，
    其中无任何 try/except 直接连库。评委机器无 MySQL 时后台线程抛异常、端口永不就绪，
    主线程只能超时 SystemExit——pythonw 下表现为"闪退"。因此必须提前主动探测，
    把连接失败转换为可读的中文提示。

    返回 (是否可连, 失败原因)。
    """
    env_path = _env_file_path()
    if not env_path.exists():
        return False, (
            f"未找到数据库配置文件：{env_path}\n"
            f"打包版请把 .env 放在 exe 同一目录；源码版请确认 agent_back/.env 存在。"
        )

    # pydantic-settings 的 env_file=".env" 是相对路径，先切到 .env 所在目录再导入配置
    os.chdir(env_path.parent)
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    try:
        from app.core.config import settings             # noqa: E402
    except Exception as exc:                              # noqa: BLE001
        return False, f"读取配置失败：{type(exc).__name__}: {exc}"

    try:
        import pymysql                                    # noqa: E402
        kwargs: dict[str, Any] = dict(
            host=settings.db_host,
            port=settings.db_port,
            user=settings.db_user,
            password=settings.db_password,
            database=settings.db_name,
            charset=settings.db_charset,
            connect_timeout=int(DB_PROBE_TIMEOUT),
        )
        if settings.db_ssl:
            kwargs["ssl"] = (
                {"ca": settings.db_ssl_ca, "check_hostname": True}
                if settings.db_ssl_ca else {"check_hostname": False}
            )
        conn = pymysql.connect(**kwargs)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        finally:
            conn.close()
        return True, ""
    except Exception as exc:                              # noqa: BLE001
        return False, _format_db_error(exc, settings)


def _format_db_error(exc: Exception, settings: Any) -> str:
    """把 pymysql 异常翻译成评委也能看懂的中文提示。"""
    text = str(exc)
    code = getattr(exc, "args", (None,))[0]
    if code in (1045, 1044) or "access denied" in text.lower():
        return (
            f"数据库拒绝访问（用户 {settings.db_user}）。\n"
            f"请检查 exe 同目录 .env 中的 DB_USER / DB_PASSWORD 是否正确。"
        )
    if code == 1049 or "unknown database" in text.lower():
        return (
            f"数据库 {settings.db_name} 不存在。\n"
            f"请先在 MySQL 中创建该库并导入 sql/ 下的建表脚本，"
            f"或修改 .env 中的 DB_NAME。"
        )
    if code in (2003, 2005, 10061) or "refused" in text.lower() or "timed out" in text.lower():
        return (
            f"无法连接数据库服务器 {settings.db_host}:{settings.db_port}。\n"
            f"请确认本机已安装并启动 MySQL 服务；评委机器若无 MySQL，"
            f"需先安装 MySQL 或将 .env 的 DB_HOST 指向可访问的数据库。"
        )
    return f"数据库连接失败：{type(exc).__name__}: {text}"


# ============================ 前置检查 ============================
def _check_prerequisites(page: str) -> None:
    # 打包模式下 app.main 已编译进 PYZ，磁盘上不存在 app/main.py 物理文件，
    # 不能再用文件存在性判断（会误报失败）；模块的真实可用性由后续 import 验证。
    if not _is_frozen() and not (BACKEND_DIR / "app" / "main.py").exists():
        raise SystemExit(f"[启动失败] 未找到后端入口：{BACKEND_DIR / 'app' / 'main.py'}")
    dist, _, build_cmd = PAGE_CONFIG[page]
    if not (dist / "index.html").exists():
        raise SystemExit(
            f"[启动失败] 未找到前端构建产物：{dist / 'index.html'}\n"
            f"请先执行：{build_cmd}"
        )


def _port_in_use() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((HOST, PORT)) == 0


# ============================ 构建应用 ============================
def _build_app(page: str):
    """导入后端应用，并把「该 page 对应的前端 dist」挂载到同一端口。"""
    # pydantic-settings 的 env_file=".env" 是相对路径，必须先切到 .env 目录，
    # 否则读不到配置（数据库 / JWT / RAG 阈值等会全部退回默认值）。
    # 打包后若 exe 同目录有 .env，_probe_database 已切到那里；这里再确保一次。
    os.chdir(_env_file_path().parent)
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    # 【打包关键修复】config.py 的 upload_dir 默认是相对路径 "uploads"，
    # 而 chdir 已切到 .env 目录（打包后 = exe 同目录），其 uploads 是空壳 →
    # 图片 / 全景图 / 3D 模型 / 语音全部 404（表现为列表占位图、详情破图）。
    # pydantic-settings 大小写不敏感映射环境变量 → UPLOAD_DIR 覆盖 upload_dir，
    # 必须在 import app 之前设置。
    os.environ["UPLOAD_DIR"] = str(_resolve_upload_dir())
    from app.main import app                       # noqa: E402
    from fastapi.responses import FileResponse, RedirectResponse  # noqa: E402
    from fastapi.staticfiles import StaticFiles     # noqa: E402

    dist = PAGE_CONFIG[page][0].resolve()
    assets = dist / "assets"

    # 静态资源目录（Vite 构建的 js/css/icons）
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    # 管理端入口别名：/admin → 根路径。管理端是独立前端、路由根为 '/'，
    # 若直接把 dist 挂在 /admin 下，其 '/assets/...' 绝对路径会解析到用户端资源而错乱；
    # 因此只做一次重定向，让管理端前端在自己根路由里正常工作。
    if page == "admin":
        @app.get("/admin", include_in_schema=False)
        @app.get("/admin/", include_in_schema=False)
        def admin_alias():
            return RedirectResponse("/", status_code=307)

    # SPA history 路由兜底：既有 API 路由注册在前，不会冲突；
    # 只有未匹配到任何 API 的 GET 请求才会落到这里，返回 index.html 由前端路由接管。
    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        candidate = (dist / full_path).resolve()
        # 防目录穿越：只允许访问 dist 内的真实文件
        if str(candidate).startswith(str(dist) + os.sep) and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(dist / "index.html"))

    return app


# ============================ 启动与停机 ============================
def _start_server(app) -> None:
    global _server, _server_thread
    import uvicorn

    # 【PyInstaller 关键修复】uvicorn 默认日志配置用字符串工厂
    # "()": "uvicorn.logging.DefaultFormatter"，onefile 打包后 logging.config.dictConfig
    # 无法在运行期解析该字符串，抛 ValueError: Unable to configure formatter 'default'，
    # 导致后台线程秒退、弹「启动失败」。显式传 log_config=None 让 uvicorn 跳过 dictConfig，
    # 日志仍受 log_level 控制，access_log 也已关闭，不影响静默运行。
    config = uvicorn.Config(
        app,
        host=HOST,
        port=PORT,
        log_level="warning",     # 静默：只保留警告与错误，不打印 request access log
        access_log=False,
        log_config=None,         # 关键：跳过 dictConfig，规避打包后 formatter 解析失败
    )
    _server = uvicorn.Server(config)
    _server_thread = threading.Thread(target=_server.run, name="uvicorn-bg", daemon=True)
    _server_thread.start()


def _wait_until_ready() -> bool:
    deadline = time.monotonic() + STARTUP_TIMEOUT
    while time.monotonic() < deadline:
        if _server and not _server.started and _server.should_exit:
            return False
        try:
            with socket.create_connection((HOST, PORT), timeout=0.5):
                return True
        except OSError:
            time.sleep(POLL_INTERVAL)
    return False


def _shutdown() -> None:
    """幂等停机：窗口关闭 / 异常退出时调用，确保 uvicorn 优雅退出。"""
    global _server
    if _server is not None and not _server.should_exit:
        _server.should_exit = True
        if _server_thread and _server_thread.is_alive():
            _server_thread.join(timeout=5)


atexit.register(_shutdown)


# ============================ 自检模式（打包验收用）============================
def _run_diagnose(page: str) -> None:
    """把各阶段检查结果写入「打包自检.txt」，不弹窗、不启服务。

    用途：打包后的 exe 在无交互桌面（如 CI / 远程桌面）运行时无法观察 tkinter 弹窗，
    用 `启动软件.exe --diagnose` 可确定性地验证资源路径与数据库连通性。
    """
    out = Path(sys.executable).resolve().parent if _is_frozen() else BASE_DIR
    report: list[str] = []
    report.append(f"运行模式: {'打包(onefile)' if _is_frozen() else '源码'}")
    report.append(f"frozen: {_is_frozen()}")
    report.append(f"_MEIPASS: {getattr(sys, '_MEIPASS', '(无)')}")
    report.append(f"BASE_DIR: {BASE_DIR}")
    backend_ok = _is_frozen() or (BACKEND_DIR / "app" / "main.py").exists()
    report.append(
        f"BACKEND_DIR: {BACKEND_DIR} | 后端入口可用: {backend_ok}"
        + ("（打包模式：模块在 PYZ 内，无物理文件属正常）" if _is_frozen() else "")
    )
    report.append(f"SQL_DIR 目标存在: {(BACKEND_DIR / 'sql' / 'rag_knowledge_chunk.sql').exists()}")
    dist, _, _ = PAGE_CONFIG[page]
    report.append(f"目标前端 dist: {dist} | index.html 存在: {(dist / 'index.html').exists()}")
    report.append(f"admin dist index.html 存在: {(ADMIN_DIST / 'index.html').exists()}")
    envp = _env_file_path()
    report.append(f".env 路径: {envp} | 存在: {envp.exists()}")
    upload_root = _resolve_upload_dir()
    n_files = sum(1 for p in Path(upload_root).rglob("*") if p.is_file())
    report.append(f"上传目录(UPLOAD_DIR): {upload_root} | 含文件数: {n_files}")
    # 数据库预检
    ok, reason = _probe_database()
    report.append(f"数据库预检: {'通过' if ok else '失败'} | {reason}")
    # 尝试导入后端应用（不启动服务）
    try:
        app = _build_app(page)
        report.append(f"后端应用导入: 成功 | 路由数: {len(app.routes)}")
    except Exception as exc:                          # noqa: BLE001
        report.append(f"后端应用导入: 失败 | {type(exc).__name__}: {exc}")
    target = out / "打包自检.txt"
    target.write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))


# ============================ 主流程 ============================
def main() -> None:
    # 打包后可能没有控制台，这里仍保留 argparse：exe 支持 "启动软件.exe --page admin"
    try:
        parser = argparse.ArgumentParser(
            description="闲物焕新 · 桌面端启动器（可指定打开的页面）"
        )
        parser.add_argument(
            "--page",
            choices=sorted(PAGE_CONFIG),
            default="user",
            help="要打开的页面：user=用户端首页 / admin=管理员工作台 / merchant=商家工作台（默认 user）",
        )
        parser.add_argument(
            "--diagnose",
            action="store_true",
            help="自检模式：把环境/资源/数据库检查结果写入 打包自检.txt 后退出（不弹窗、不启服务），用于打包验收",
        )
        args = parser.parse_args()
        page = args.page
        if args.diagnose:
            _run_diagnose(page)
            return
    except SystemExit:
        # --help 等场景；图形化运行时忽略
        return

    _, path, _ = PAGE_CONFIG[page]
    url = f"{BASE_URL}{path}"

    # [0/6] 上传目录（必须在 [4] _probe_database 之前：它 import settings 单例，
    # 若此时尚未设置 UPLOAD_DIR，单例会固化相对路径 "uploads"，打包后指向空目录
    # dist/uploads，导致图片/全景图/3D 模型/语音全部 404）
    os.environ["UPLOAD_DIR"] = str(_resolve_upload_dir())

    # [1/6] 资源检查
    try:
        _check_prerequisites(page)
    except SystemExit as exc:
        _show_error("闲物焕新 - 启动失败", str(exc))
        return

    # [2/6] 端口检查
    if _port_in_use():
        _show_error(
            "闲物焕新 - 启动失败",
            f"端口 {PORT} 已被占用。\n请关闭占用该端口的程序后重试，或结束残留的 python 进程。",
        )
        return

    # [3/6] 配置检查（安全：exe 未内置 .env，缺失时给出专门的"未找到配置"提示）
    if not _env_file_path().exists():
        _show_error(
            "闲物焕新 - 未找到配置",
            "出于安全原因，本 exe 未内置 .env（数据库密码 / API Key 不随包分发）。\n"
            "请将配置好的 .env 放在 启动软件.exe 同一目录，然后重新双击运行。\n"
            "模板可参考项目 agent_back/.env.example，至少包含 "
            "DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME。",
        )
        return

    # [4/6] 数据库预检（关键：把"闪退"变成可读提示）
    ok, reason = _probe_database()
    if not ok:
        _show_error("闲物焕新 - 数据库连接失败", reason)
        return

    # [5/6] 加载后端应用 + 启动服务
    try:
        app = _build_app(page)
        _start_server(app)
        if not _wait_until_ready():
            _shutdown()
            _show_error(
                "闲物焕新 - 启动失败",
                f"{STARTUP_TIMEOUT:.0f} 秒内服务未就绪。请检查后端日志或数据库配置。",
            )
            return
    except Exception as exc:                          # noqa: BLE001
        _shutdown()
        _show_exception("闲物焕新 - 启动失败", exc)
        return

    # [6/6] 打开桌面窗口
    try:
        import webview
    except ImportError:
        _shutdown()
        _show_error(
            "闲物焕新 - 启动失败",
            "缺少 pywebview。Windows 还需系统已安装 Edge WebView2 Runtime（Win10/11 通常自带）。",
        )
        return

    page_title = {
        "user": WINDOW_TITLE,
        "admin": "闲物焕新 - 管理员工作台",
        "merchant": "闲物焕新 - 商家工作台",
    }[page]

    window = webview.create_window(
        page_title,
        url,
        width=WINDOW_WIDTH,
        height=WINDOW_HEIGHT,
        min_size=(800, 600),
    )
    try:
        webview.start()          # 阻塞直到窗口关闭（必须在主线程调用）
    finally:
        _shutdown()


if __name__ == "__main__":
    main()
