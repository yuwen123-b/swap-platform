# -*- coding: utf-8 -*-
"""闲物焕新 · 桌面 App 启动器（用户端）

打包为带图标的独立 exe 放到桌面，双击即转发启动主程序 启动软件.exe：
    pyinstaller -F -w --icon assets/app.ico --name 闲物焕新 desktop/launcher_user.py

查找顺序：启动器同目录 → D:/Project/dist，便于桌面与整体搬移两种部署。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PAGE = "user"                 # user 端不传 --page（默认即用户端）
EXE_NAME = "启动软件.exe"


def _find_main() -> Path | None:
    if getattr(sys, "frozen", False):
        here = Path(sys.executable).resolve().parent
    else:
        here = Path(__file__).resolve().parent
    for cand in (here / EXE_NAME, Path(r"D:\Project\dist") / EXE_NAME):
        if cand.exists():
            return cand
    return None


def _alert(msg: str) -> None:
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        messagebox.showerror("闲物焕新", msg)
        root.destroy()
    except Exception:
        pass


def main() -> None:
    target = _find_main()
    if target is None:
        _alert("未找到主程序 启动软件.exe。\n请把本启动器与主程序放在同一目录，或确认 D:/Project/dist 存在。")
        return
    args = [str(target)]
    if PAGE != "user":
        args += ["--page", PAGE]
    # 立即返回，不等待主程序退出；主程序自带数据库预检与友好报错
    subprocess.Popen(args, cwd=str(target.parent))


if __name__ == "__main__":
    main()
