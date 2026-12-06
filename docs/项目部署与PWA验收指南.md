# 项目部署与 PWA 验收指南

> 项目：闲物焕新 · 社区旧物循环 AI 平台
> 版本：2026-12-05 ｜ 覆盖：云端 Pages 部署、手机端 PWA、桌面单文件 exe 三条交付线
> 适用：后续交接、复盘、答辩演示准备

---

## 1. 交付形态总览

| 形态 | 入口 | 技术 | 适用场景 |
|---|---|---|---|
| 云端 Web / PWA | `https://swap-manual.pages.dev`（用户端）、`https://swap-platform.pages.dev/login`（管理端） | Vue3 + Cloudflare Pages + `_worker.js` 反向代理 | 手机/任意浏览器，评委最常用 |
| 桌面 exe | `启动软件.exe`（41MB 单文件）+ 桌面启动器 | PyInstaller onefile + PyWebView + uvicorn | 私有化演示、断网环境 |
| 后端 | ngrok 隧道 → 本机 uvicorn（8000 端口） | FastAPI + MySQL | 三形态共用同一后端 API |

---

## 2. 云端部署流程（Cloudflare Pages）

### 2.1 架构

```
手机/电脑浏览器
   │  https://swap-manual.pages.dev
   ▼
Cloudflare Pages（静态托管 agent_front/dist + PWA 资源）
   │  /api/* 由 _worker.js 服务端转发
   ▼
ngrok 隧道（免费版）
   ▼
本机 uvicorn 127.0.0.1:8000（FastAPI + MySQL）
```

### 2.2 构建配置（Pages 项目设置）

| 配置项 | 值 |
|---|---|
| 生产分支 | `main`（push 即自动构建） |
| 构建命令 | 见项目设置（前端在 `agent_front/` 子目录，注意工作目录） |
| 输出目录 | `agent_front/dist` |
| 环境变量 | `NGROK_UPSTREAM`（可选，覆盖 `_worker.js` 内的 FALLBACK 地址） |

### 2.3 发布步骤

1. 本地提交：`git add → git commit`（本次采用分主题提交，见附录 A）；
2. 推送：`git push origin main`；
3. Pages 自动构建（通常 1~5 分钟）；
4. **验证新版本生效**：打开线上首页查看源码中 `assets/index-*.js` 指纹是否变化，或探测 `/sw.js` 应返回 `text/javascript` 而非 `text/html`（返回 HTML = 新构建未生效，404 被 SPA 兜底接管）。

### 2.4 排错速查

| 现象 | 定位 | 处理 |
|---|---|---|
| push 后线上无变化 | Pages 控制台 Deployments 页看最新构建状态 | Queued/Building=等待；Failed=看日志 |
| 构建失败：Node 版本 | 日志含 engine 不兼容 | 项目设置 Environment variable 加 `NODE_VERSION`（Vite 6 需 ≥18） |
| 构建失败：tsc 报错 | 本地 `npm run build` 复现 | 修类型错误后再 push（build 已含 `tsc --noEmit` 前置门禁） |
| `/api/*` 返回 ngrok 拦截页 | `_worker.js` 未生效 | 确认 `public/_worker.js` 在 dist 根，push 触发重建 |
| ngrok 地址变了 | 后端日志看新地址 | 改 `_worker.js` 的 `FALLBACK_UPSTREAM` 或 Pages 环境变量，push |

---

## 3. PWA 实现要点（交接必读）

### 3.1 文件清单（均在 `agent_front/`）

| 文件 | 作用 |
|---|---|
| `vite.config.js` | **PWA 核心**：`vite-plugin-pwa` 插件配置（manifest 内联声明、workbox 策略） |
| `dist/manifest.json` | 应用清单（插件生成）：standalone 全屏、竖屏、主题色 #2f855a、4 图标 |
| `dist/sw.js` + `workbox-*.js` | Service Worker（插件生成，generateSW 模式，141 个预缓存条目） |
| `dist/registerSW.js` | 自动注册脚本（插件 build 时注入 index.html） |
| `public/icons/` | 192/512/maskable×2/apple-touch-180（源图 `assets/app_icon_ai.png` 缩放） |
| `index.html` | manifest 与 registerSW 由插件自动注入；手写的 apple-touch-icon + iOS 全屏 meta 保留 |

> 历史说明：PWA 最初为手写 `public/sw.js` + `manifest.webmanifest` 方案，后切换为 `vite-plugin-pwa`（0 新增运行时依赖，workbox 仅进构建链）。手写文件已删除，`public/` 下同名文件会与插件产物冲突，勿再手动放置。

### 3.2 缓存策略（三条互斥，改动前必读）

| 请求 | 策略 | 原因 |
|---|---|---|
| `/api/*`、签名图片 URL | **Network-Only，绝不缓存**（navigateFallbackDenylist 排除） | 后端经 ngrok 中转，缓存会造成"看到旧数据" |
| 构建产物（`assets/*`、图标等 141 条） | **预缓存**（install 时全部落 Cache Storage） | Vite hash 文件名不可变，永不冲突 |
| 页面导航 | 精确匹配预缓存的 `index.html` 应用壳 | 断网时仍可打开页面，接口异常由前端自身提示 |

### 3.3 版本升级

改任何前端代码后正常 `npm run build` 即可：产物文件名 hash 变化 → 预缓存清单变化 → SW 自动比对更新（`registerType: 'autoUpdate'`，新版本安装后自动接管），并 `cleanupOutdatedCaches` 清理旧缓存，**无需手动升版本**。

### 3.4 桌面端与 PWA 的关系

exe 与云端共用同一个 `agent_front/dist`。SW 在 WebView2 中注册无副作用；若需隔离，`main.js` 注册处可加打包环境判断（当前未加，实测无影响）。

---

## 4. 手机端 PWA 验收清单

> 前置：后端服务在线（ngrok 隧道正常）、Pages 新版本已生效（见 2.3 第 4 步）。

### 4.1 Android Chrome（Pixel/小米/华为等）

| # | 测试项 | 操作 | 预期结果 | 通过 |
|---|---|---|---|---|
| A1 | 安装资格 | 打开首页 → 菜单(⋮) | 出现「安装应用/添加到主屏幕」项（有 SW + manifest 才会出现） | ☐ |
| A2 | 安装体验 | 点安装 | 弹原生安装确认框（非浏览器内简易气泡） | ☐ |
| A3 | 图标 | 确认安装 | 桌面出现闲物焕新图标（maskable 图标圆形裁切后主体完整） | ☐ |
| A4 | 全屏无地址栏 | 从桌面图标打开 | 独立任务窗口、无浏览器地址栏；状态栏色与主题色一致 | ☐ |
| A5 | 竖屏锁定 | 打开后旋转手机 | 保持竖屏（manifest orientation=portrait） | ☐ |
| A6 | 应用列表 | 设置→应用 | 「闲物焕新」出现在应用列表，可单独卸载 | ☐ |
| A7 | 在线数据 | 打开首页/列表 | 物品列表正常加载（API 经代理可达） | ☐ |
| A8 | 离线壳 | 开飞行模式 → 从桌面图标打开 | 应用壳正常打开（预缓存 index.html），接口报错提示而非恐龙页 | ☐ |
| A9 | 缓存静态资源 | 飞行模式 → 再开 | 页面壳与图标秒开（Cache-First 生效） | ☐ |
| A10 | 恢复联网 | 关飞行模式 → 点「重新加载」 | 数据恢复加载 | ☐ |
| A11 | API 不缓存 | 修改一条数据 → 刷新 | 列表立即反映新数据（无旧缓存干扰） | ☐ |
| A12 | SW 更新 | 发新版本后访问 | 正常浏览；二次访问后新版本生效（activate 清旧缓存） | ☐ |

### 4.2 iOS Safari（iPhone）

| # | 测试项 | 操作 | 预期结果 | 通过 |
|---|---|---|---|---|
| B1 | 添加到主屏 | Safari 打开首页 → 分享(↑) → 「添加到主屏幕」 | 取名页显示应用名与图标（apple-touch-icon） | ☐ |
| B2 | 全屏 | 从主屏图标打开 | 无 Safari 工具栏/地址栏（apple-mobile-web-app-capable） | ☐ |
| B3 | 状态栏 | 查看 | 状态栏样式正常（default），刘海屏内容不被裁切（viewport-fit=cover） | ☐ |
| B4 | 离线壳 | 开飞行模式 → 从主屏打开 | 应用壳正常打开（iOS Safari ≥16 对 SW 支持良好） | ☐ |
| B5 | 数据在线恢复 | 关飞行模式 → 重开 | 数据正常加载 | ☐ |
| B6 | 已知限制确认 | — | iOS 无安装弹窗（必须手动分享添加）、删除主屏图标即卸载——均属预期，不算缺陷 | ☐ |

### 4.3 桌面浏览器回归（Chrome/Edge）

| # | 测试项 | 预期结果 | 通过 |
|---|---|---|---|
| C1 | 地址栏安装图标 | 出现「安装」图标（manifest+SW 就绪标志） | ☐ |
| C2 | DevTools→Application→Service Workers | sw.js 状态 activated and running | ☐ |
| C3 | DevTools→Application→Cache Storage | 存在 workbox 预缓存（含 index.html 与 icons），共 141 条 | ☐ |
| C4 | Network 面板勾 Offline → 刷新 | 页面壳可打开，API 请求失败但不白屏 | ☐ |
| C5 | Lighthouse → PWA 类别 | Installable=通过；无控制台报错 | ☐ |
| C6 | 桌面 exe 回归 | 双击 `启动软件.exe` 正常运行（dist 更新后无副作用） | ☐ |

### 4.4 验收结论记录

- 验收日期：____________ ｜ 测试机型：____________
- 通过情况：Android __/12 ｜ iOS __/6 ｜ 桌面 __/6
- 遗留问题：

---

## 5. 桌面 exe 交付（简要，详见《PyInstaller打包指南.md》）

1. 打包：`agent_back/.venv/Scripts/pyinstaller.exe 启动软件.spec --noconfirm --clean`；
2. 运行前提：exe 同目录放置 `.env`（**exe 不含任何真实凭据**，缺配置弹友好提示）；
3. 三入口：直接双击=用户端；`启动软件.exe --page admin`=管理端；`--page merchant`=商家端（共用 8000 端口，不可同开）；
4. 自检：`启动软件.exe --diagnose` 生成 `打包自检.txt`。

---

## 附录 A：本次（2026-12-05）分主题提交记录

| Commit | 主题 |
|---|---|
| `5a72c38` | chore: 忽略 pytest 临时目录、打包自检产物与 CLI 自动生成的 spec |
| `210d2a1` | feat(rag): 轻量 BM25 检索增强、幻觉防御与 ai_log 全链路 |
| `9adb8fc` | refactor(front): 核心 API/Store 层 TypeScript 化与构建优化 |
| `731078a` | feat(desktop): PyWebView/PyInstaller 单文件 exe 桌面端私有化部署 |
| `12cc198` | docs: 国赛/省赛材料、部署指南与后端 README |
| `e4bf6a9` | feat(pwa): 手机端 PWA——可安装、全屏、离线兜底 |

> push 时远程领先一个网页端提交（根 README），已 `git rebase origin/main` 干净合入后重推。
