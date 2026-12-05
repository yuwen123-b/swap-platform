# -*- coding: utf-8 -*-
"""闲物焕新：省赛提交与国赛要求对照分析 Excel 生成脚本"""
try:
    import openpyxl
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "openpyxl>=3.1.0"])
    import openpyxl

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.chart import BarChart, Reference
from openpyxl.utils import get_column_letter


def xl_color(css_hex: str) -> str:
    value = css_hex.removeprefix("#").upper()
    if len(value) != 6:
        raise ValueError(f"Expected #RRGGBB, got: {css_hex}")
    return "FF" + value


# ---- 配色常量（商务蓝）----
XL_HEAD = xl_color("#4472C4")       # 表头背景
XL_HEAD_FONT = xl_color("#FFFFFF")
XL_TITLE = xl_color("#2F5597")      # 标题背景
XL_LIGHT = xl_color("#D9E2F3")      # 浅底
XL_KPI = xl_color("#EDF2FB")
XL_BORDER = xl_color("#BFBFBF")
XL_GREEN_BG = xl_color("#C6EFCE"); XL_GREEN_FT = xl_color("#006100")
XL_RED_BG = xl_color("#FFC7CE");   XL_RED_FT = xl_color("#9C0006")
XL_YEL_BG = xl_color("#FFEB9C");   XL_YEL_FT = xl_color("#9C6500")
XL_WHITE = xl_color("#FFFFFF")
XL_DARK = xl_color("#1A1A1A")

thin = Side(style="thin", color=XL_BORDER)
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
FONT_CN = "微软雅黑"
F_TITLE = Font(name=FONT_CN, size=15, bold=True, color=XL_WHITE)
F_HEAD = Font(name=FONT_CN, size=10, bold=True, color=XL_HEAD_FONT)
F_BODY = Font(name=FONT_CN, size=10, color=XL_DARK)
F_KPI_LABEL = Font(name=FONT_CN, size=10, color=XL_HEAD)
F_KPI_VAL = Font(name=FONT_CN, size=18, bold=True, color=XL_TITLE)
F_SECT = Font(name=FONT_CN, size=11, bold=True, color=XL_TITLE)
AL_C = Alignment(horizontal="center", vertical="center", wrap_text=True)
AL_L = Alignment(horizontal="left", vertical="center", wrap_text=True)
FILL_HEAD = PatternFill("solid", fgColor=XL_HEAD)
FILL_TITLE = PatternFill("solid", fgColor=XL_TITLE)
FILL_LIGHT = PatternFill("solid", fgColor=XL_LIGHT)
FILL_KPI = PatternFill("solid", fgColor=XL_KPI)

wb = Workbook()
wb.properties.title = "闲物焕新 省赛与国赛对照分析"

# ======================================================================
# 数据定义
# ======================================================================

# 提交物对照：序号/材料/省赛现状/国赛要求/对照结论/建议动作
submit_rows = [
    [1, "技术文档 PDF", "28 页，含架构/AI/功能/测试；图片已精简", "PDF 格式且不超过 30 页", "达标", "保留 28 页版式；补 AI 选型理由、优化策略、创新点表（国赛新增硬性要求）"],
    [2, "作品介绍 PDF", "5 页，四大AI亮点 + 落地情况 + 关键技术", "无强制页数；需体现项目亮点", "可复用", "直接沿用；把四大亮点与国赛六维评分维度对齐表述"],
    [3, "演示视频 MP4", "14.5MB，本地真实环境录制（时长/分辨率未核实）", "MP4、5–8 分钟、分辨率 ≥1080p、普通话可配字幕", "待确认", "核验时长与分辨率；不足 1080p 或超 8 分钟需重录（V2 定稿话术已备）"],
    [4, "源码 zip", "430 文件；含 .env.example/Dockerfile/_worker.js；无仓库根目录 README", "Public 仓库 + README + 完整 Git 历史 + 环境变量模板 + 无密钥", "有缺口", "从省赛包恢复 55 行根目录 README 并提交；_worker.js 的 ngrok 地址改环境变量占位符；确认 Git 历史完整"],
    [5, "在线演示说明 txt", "3 类测试账号 + “以视频为准”示弱声明", "在线演示为可选加分项，评审期间须保持可用", "待确认", "改正面表述“已部署 Cloudflare Pages + 同源代理”，弱化“以视频为准”；测试账号保留"],
]

# 评分维度对照：维度/权重/细分考察点/分值/作品现状/评估/缺口与动作
score_rows = [
    ["AI 技术深度", 0.35, "大模型集成质量", 0.08, "8 类国产模型 + 三级降级 + ai_log 治理", "强", "补“选型理由 + Prompt 设计 + 输出稳定可控”的论述"],
    ["AI 技术深度", 0.35, "Agent/工作流设计", 0.08, "意图分流 + function-calling 工具调用", "强", "强调规划、工具调用、自主决策链；配架构图"],
    ["AI 技术深度", 0.35, "RAG 技术应用", 0.06, "仅 text-embedding-v4 配置项 + item_knowledge 空表", "缺口", "【最高优先】落地最小 RAG：知识切块向量化接入助手，6 分可从 0 捡回"],
    ["AI 技术深度", 0.35, "多模态能力", 0.05, "文本/图像/语音/3D 四模态已集成", "强", "展示多模态融合流程；视频模态非必需，不必硬加"],
    ["AI 技术深度", 0.35, "AI 安全与可控性", 0.04, "仅 3D 服务有风控，缺通用过滤", "弱", "加输入敏感词过滤 + 提示词注入防护 + 输出兜底审核"],
    ["AI 技术深度", 0.35, "MCP/工具集成", 0.04, "高德地图 + 图表，SSE 与 streamable_http 双协议", "强", "突出两种传输协议与事件循环隔离工程亮点"],
    ["创新性", 0.25, "选题创新", 0.10, "社区旧物循环 + 助老助残真实场景", "强", "用真实痛点数据强化“未被满足的需求”"],
    ["创新性", 0.25, "技术方案创新", 0.08, "图生 3D + 积分双闭环 + 三级降级", "强", "3D 与 360°对比表直接可用"],
    ["创新性", 0.25, "交互模式创新", 0.07, "双 Tab + 语音助老 + 三态卡片", "强", "助老交互创新重点展示"],
    ["前端工程质量", 0.10, "前端代码质量（含 TypeScript）", 0.04, "纯 JavaScript，无 TypeScript", "弱", "【明确扣分点】核心 api/store/工具改 TS 或补 .d.ts"],
    ["前端工程质量", 0.10, "组件化与架构设计", 0.03, "Vue3 <script setup> + Pinia + 三端布局分层", "达标", "保持；文档补组件分层图"],
    ["前端工程质量", 0.10, "前端性能优化", 0.03, "首屏 bundle 2.5MB 偏大，已有懒加载", "中", "路由级懒加载 + Three.js/ECharts 按需加载"],
    ["实用性", 0.10, "场景真实性", 0.05, "面向社区真实需求，34 表 143 接口", "强", "用真实数据与核销闭环佐证"],
    ["实用性", 0.10, "解决方案有效性", 0.05, "双闭环 + 即时变现，优于传统撮合", "强", "强调相比 C2C 的效率优势"],
    ["用户体验", 0.10, "UI 设计与视觉表现", 0.04, "移动端 H5 + 助老大字号", "中", "统一响应式设计与视觉规范"],
    ["用户体验", 0.10, "前端交互体验", 0.03, "转场与操作反馈已有基础", "中", "补加载骨架态、优雅转场"],
    ["用户体验", 0.10, "AI 交互体验", 0.03, "流式输出 + 助老思考三态卡片", "中", "其余页面补 AI 思考态可视化与错误边界"],
    ["社会价值与商业潜力", 0.10, "社会价值", 0.05, "助老助残 + 双碳 + 社区经济", "强", "量化碳减排与适老化社会效益"],
    ["社会价值与商业潜力", 0.10, "商业潜力", 0.05, "积分生态 + 平台抽佣 + 回收差价", "强", "补商业模式与可持续性测算"],
]

# 改进清单：序号/优先级/改进项/所属维度/当前状态/具体动作/权重影响/预计工时
improve_rows = [
    [1, "P0", "补仓库根目录 README", "提交规范", "缺失", "从省赛 zip 恢复 55 行 README，删掉“以视频为准”示弱话术", "资格线", "5 分钟"],
    [2, "P0", "落地最小 RAG 模块", "AI 深度-RAG", "未实现", "text-embedding-v4 + item_knowledge 空表，知识切块向量化接入智能体", "6 分", "1–2 天"],
    [3, "P0", "技术文档补 AI 选型理由/优化策略/创新点表", "技术文档", "部分", "按国赛表4要求补章节：为何选 DeepSeek/Qwen/混元3D、降级工程权衡、创新点单列", "硬性要求", "半天"],
    [4, "P1", "AI 安全过滤层", "AI 深度-安全", "弱", "输入敏感词过滤 + 提示词注入防护 + 输出兜底审核，落 ai_log", "4 分", "半天"],
    [5, "P1", "前端核心模块 TypeScript 化", "前端工程", "纯 JS", "api 层/store/工具函数改 TS 或补 .d.ts 类型定义", "4 分", "1 天"],
    [6, "P1", "_worker.js 地址改环境变量", "提交规范", "暴露 ngrok", "改为读取环境变量占位符，仓库不留内网穿透地址", "叙事一致性", "10 分钟"],
    [7, "P1", "核验视频时长/分辨率", "演示视频", "待确认", "ffprobe 核验 5–8 分钟 / ≥1080p；不达标用 V2 话术重录", "硬性要求", "5 分钟"],
    [8, "P2", "在线演示口径调整", "提交规范", "示弱表述", "改正面表述“已部署 CF Pages + 同源代理”，保留 3 类测试账号", "加分项", "10 分钟"],
    [9, "P2", "前端性能优化懒加载", "前端工程", "中", "路由级懒加载 + Three.js/ECharts 按需加载，压缩首屏", "3 分", "半天"],
    [10, "P2", "AI 交互体验补强", "用户体验", "中", "统一 AI 思考态可视化、流式渲染、错误边界与加载骨架", "3 分", "半天"],
    [11, "P2", "答辩彩排", "决赛答辩", "未开始", "背熟素材文档“踩雷写法”清单，防止被问穿（多智能体/RAG/自研3D）", "30% 权重", "2 天"],
]

time_rows = [
    ["报名开始", "2026-12-10", "作品题赛制"],
    ["报名截止", "2026-12-21", "—"],
    ["作品提交截止", "2026-12-27", "提交后不得修改，材料须提前定稿"],
    ["决赛答辩", "待组委会通知", "现场答辩占决赛总分 30%"],
]

# ======================================================================
# Sheet 2: 提交物对照（先建明细，供总览引用）
# ======================================================================
ws2 = wb.active
ws2.title = "提交物对照"
SUB_HEAD = ["序号", "提交材料", "省赛现状", "国赛要求", "对照结论", "建议动作"]
SUB_END = 2 + len(submit_rows)  # 7

ws2.merge_cells(start_row=1, start_column=1, end_row=1, end_column=6)
c = ws2.cell(1, 1, "一、省赛提交物 × 国赛提交要求对照")
c.font = F_TITLE; c.fill = FILL_TITLE; c.alignment = AL_C
ws2.row_dimensions[1].height = 28
for j, h in enumerate(SUB_HEAD, 1):
    cc = ws2.cell(2, j, h); cc.font = F_HEAD; cc.fill = FILL_HEAD; cc.alignment = AL_C; cc.border = BORDER
for i, row in enumerate(submit_rows, 3):
    for j, v in enumerate(row, 1):
        cc = ws2.cell(i, j, v); cc.font = F_BODY; cc.border = BORDER
        cc.alignment = AL_C if j in (1, 5) else AL_L
# 条件格式：对照结论
rng = f"E3:E{SUB_END}"
ws2.conditional_formatting.add(rng, FormulaRule(formula=[f'OR(E3="达标",E3="可复用")'], fill=PatternFill("solid", fgColor=XL_GREEN_BG), font=Font(color=XL_GREEN_FT)))
ws2.conditional_formatting.add(rng, FormulaRule(formula=['E3="待确认"'], fill=PatternFill("solid", fgColor=XL_YEL_BG), font=Font(color=XL_YEL_FT)))
ws2.conditional_formatting.add(rng, FormulaRule(formula=['E3="有缺口"'], fill=PatternFill("solid", fgColor=XL_RED_BG), font=Font(color=XL_RED_FT)))
for col, w in zip("ABCDEF", [6, 16, 34, 34, 12, 46]):
    ws2.column_dimensions[col].width = w
ws2.freeze_panes = "A3"

# ======================================================================
# Sheet 3: 评分维度对照
# ======================================================================
ws3 = wb.create_sheet("评分维度对照")
SC_HEAD = ["评分维度", "权重", "细分考察点", "分值占比", "作品现状（附代码依据）", "评估", "缺口与改进动作"]
SC_END = 2 + len(score_rows)  # 21

ws3.merge_cells(start_row=1, start_column=1, end_row=1, end_column=7)
c = ws3.cell(1, 1, "二、国赛六维评分标准 × 作品现状逐项对照（AI 技术深度权重最高 35%）")
c.font = F_TITLE; c.fill = FILL_TITLE; c.alignment = AL_C
ws3.row_dimensions[1].height = 28
for j, h in enumerate(SC_HEAD, 1):
    cc = ws3.cell(2, j, h); cc.font = F_HEAD; cc.fill = FILL_HEAD; cc.alignment = AL_C; cc.border = BORDER
for i, row in enumerate(score_rows, 3):
    for j, v in enumerate(row, 1):
        cc = ws3.cell(i, j, v); cc.font = F_BODY; cc.border = BORDER
        cc.alignment = AL_C if j in (2, 4, 6) else AL_L
    ws3.cell(i, 2).number_format = "0%"
    ws3.cell(i, 4).number_format = "0%"
# 条件格式：评估
rng = f"F3:F{SC_END}"
ws3.conditional_formatting.add(rng, FormulaRule(formula=[f'OR(F3="强",F3="达标")'], fill=PatternFill("solid", fgColor=XL_GREEN_BG), font=Font(color=XL_GREEN_FT)))
ws3.conditional_formatting.add(rng, FormulaRule(formula=[f'OR(F3="中",F3="弱")'], fill=PatternFill("solid", fgColor=XL_YEL_BG), font=Font(color=XL_YEL_FT)))
ws3.conditional_formatting.add(rng, FormulaRule(formula=['F3="缺口"'], fill=PatternFill("solid", fgColor=XL_RED_BG), font=Font(color=XL_RED_FT)))
for col, w in zip("ABCDEFG", [20, 8, 26, 10, 40, 9, 46]):
    ws3.column_dimensions[col].width = w
ws3.freeze_panes = "A3"
ws3.auto_filter.ref = f"A2:G{SC_END}"

# ======================================================================
# Sheet 4: 改进清单
# ======================================================================
ws4 = wb.create_sheet("改进清单")
IM_HEAD = ["序号", "优先级", "改进项", "所属维度", "当前状态", "具体动作", "权重影响", "预计工时"]
IM_END = 2 + len(improve_rows)  # 13

ws4.merge_cells(start_row=1, start_column=1, end_row=1, end_column=8)
c = ws4.cell(1, 1, "三、改进行动清单（P0 必须 / P1 增强 / P2 打磨；提交截止 2026-12-27）")
c.font = F_TITLE; c.fill = FILL_TITLE; c.alignment = AL_C
ws4.row_dimensions[1].height = 28
for j, h in enumerate(IM_HEAD, 1):
    cc = ws4.cell(2, j, h); cc.font = F_HEAD; cc.fill = FILL_HEAD; cc.alignment = AL_C; cc.border = BORDER
for i, row in enumerate(improve_rows, 3):
    for j, v in enumerate(row, 1):
        cc = ws4.cell(i, j, v); cc.font = F_BODY; cc.border = BORDER
        cc.alignment = AL_C if j in (1, 2, 5, 7, 8) else AL_L
# 条件格式：优先级
rng = f"B3:B{IM_END}"
ws4.conditional_formatting.add(rng, FormulaRule(formula=['B3="P0"'], fill=PatternFill("solid", fgColor=XL_RED_BG), font=Font(color=XL_RED_FT)))
ws4.conditional_formatting.add(rng, FormulaRule(formula=['B3="P1"'], fill=PatternFill("solid", fgColor=XL_YEL_BG), font=Font(color=XL_YEL_FT)))
ws4.conditional_formatting.add(rng, FormulaRule(formula=['B3="P2"'], fill=PatternFill("solid", fgColor=XL_GREEN_BG), font=Font(color=XL_GREEN_FT)))
for col, w in zip("ABCDEFGH", [6, 9, 30, 16, 12, 50, 12, 11]):
    ws4.column_dimensions[col].width = w
ws4.freeze_panes = "A3"
ws4.auto_filter.ref = f"A2:H{IM_END}"

# ======================================================================
# Sheet 1: 总览看板（放最前，引用明细）
# ======================================================================
ws1 = wb.create_sheet("总览看板", 0)
ws1.merge_cells("A1:F1")
c = ws1.cell(1, 1, "闲物焕新 · 省赛提交与国赛要求对照分析")
c.font = F_TITLE; c.fill = FILL_TITLE; c.alignment = AL_C
ws1.row_dimensions[1].height = 34
ws1.merge_cells("A2:F2")
c = ws1.cell(2, 1, "数据来源：全国总决赛赛事安排.docx + 省赛提交物（团队40383）｜生成日期 2026-12-01｜提交截止 2026-12-27（提交后不得修改）")
c.font = Font(name=FONT_CN, size=9, color=XL_HEAD); c.alignment = AL_C
ws1.row_dimensions[2].height = 22

# KPI 区（第4行标签，第5行数值）—— 公式引用明细
kpis = [
    ("A", "B", "提交材料数", f"=COUNTA(提交物对照!B3:B{SUB_END})"),
    ("C", "D", "达标/可复用", f'=COUNTIF(提交物对照!E3:E{SUB_END},"达标")+COUNTIF(提交物对照!E3:E{SUB_END},"可复用")'),
    ("E", "F", "改进项总数", f"=COUNTA(改进清单!C3:C{IM_END})"),
]
for lc, vc, label, formula in kpis:
    ws1.merge_cells(f"{lc}4:{vc}4"); ws1.merge_cells(f"{lc}5:{vc}5")
    a = ws1.cell(4, openpyxl.utils.column_index_from_string(lc), label); a.font = F_KPI_LABEL; a.fill = FILL_KPI; a.alignment = AL_C
    b = ws1.cell(5, openpyxl.utils.column_index_from_string(lc), formula); b.font = F_KPI_VAL; b.fill = FILL_KPI; b.alignment = AL_C
ws1.row_dimensions[4].height = 20; ws1.row_dimensions[5].height = 38

# 第二个 KPI 行（P0 / 缺口项 / 权重合计）
kpis2 = [
    ("A", "B", "P0 紧急项", f'=COUNTIF(改进清单!B3:B{IM_END},"P0")'),
    ("C", "D", "评分缺口/弱项", f'=COUNTIF(评分维度对照!F3:F{SC_END},"缺口")+COUNTIF(评分维度对照!F3:F{SC_END},"弱")'),
    ("E", "F", "六维权重合计", f"=SUM(评分维度对照!D3:D{SC_END})"),
]
for lc, vc, label, formula in kpis2:
    ws1.merge_cells(f"{lc}7:{vc}7"); ws1.merge_cells(f"{lc}8:{vc}8")
    a = ws1.cell(7, openpyxl.utils.column_index_from_string(lc), label); a.font = F_KPI_LABEL; a.fill = FILL_LIGHT; a.alignment = AL_C
    b = ws1.cell(8, openpyxl.utils.column_index_from_string(lc), formula); b.font = F_KPI_VAL; b.fill = FILL_LIGHT; b.alignment = AL_C
ws1.cell(8, 6).number_format = "0%"  # 权重合计显示为百分比
ws1.row_dimensions[7].height = 20; ws1.row_dimensions[8].height = 38

# 六维评分概览表（第10行区块标题，第11行表头，第12-17行数据）
ws1.merge_cells("A10:F10")
c = ws1.cell(10, 1, "六维评分概览（权重为国标；缺口数由明细表统计）"); c.font = F_SECT; c.fill = FILL_LIGHT; c.alignment = AL_L
oh = ["评分维度", "权重", "考察点数", "缺口/弱项数", "作品评估", "关键提示"]
for j, h in enumerate(oh, 1):
    cc = ws1.cell(11, j, h); cc.font = F_HEAD; cc.fill = FILL_HEAD; cc.alignment = AL_C; cc.border = BORDER

dims = ["AI 技术深度", "创新性", "前端工程质量", "实用性", "用户体验", "社会价值与商业潜力"]
wts = [0.35, 0.25, 0.10, 0.10, 0.10, 0.10]
assess = ["强项为主·RAG/安全缺失", "全部强项", "TS 缺失·性能中等", "全部强项", "中等·可补强", "全部强项"]
hints = ["最高权重，补 RAG(6%)+AI安全(4%)", "保持，文档对齐维度表述", "补 TypeScript(4%)+懒加载(3%)", "真实场景，稳住即可", "补思考态/错误边界(3%)", "量化碳减排与商业模式"]
for i, (dim, wt, asse, hint) in enumerate(zip(dims, wts, assess, hints), 12):
    ws1.cell(i, 1, dim)
    ws1.cell(i, 2, wt).number_format = "0%"
    ws1.cell(i, 3, f'=COUNTIF(评分维度对照!A3:A{SC_END},A{i})')
    ws1.cell(i, 4, f'=COUNTIFS(评分维度对照!A3:A{SC_END},A{i},评分维度对照!F3:F{SC_END},"缺口")+COUNTIFS(评分维度对照!A3:A{SC_END},A{i},评分维度对照!F3:F{SC_END},"弱")')
    ws1.cell(i, 5, asse)
    ws1.cell(i, 6, hint)
    for j in range(1, 7):
        cc = ws1.cell(i, j); cc.font = F_BODY; cc.border = BORDER
        cc.alignment = AL_C if j in (2, 3, 4) else AL_L
# 合计行
tr = 18
ws1.cell(tr, 1, "合计"); ws1.cell(tr, 2, f"=SUM(B12:B17)").number_format = "0%"
ws1.cell(tr, 3, f"=SUM(C12:C17)"); ws1.cell(tr, 4, f"=SUM(D12:D17)")
for j in range(1, 7):
    cc = ws1.cell(tr, j); cc.font = Font(name=FONT_CN, size=10, bold=True, color=XL_WHITE); cc.fill = FILL_TITLE; cc.border = BORDER; cc.alignment = AL_C if j in (2,3,4) else AL_L

# 柱状图：六维权重
chart = BarChart()
chart.type = "col"; chart.style = 10
chart.title = "国赛六维评分权重"
chart.y_axis.title = "权重"
chart.height = 7.5; chart.width = 15
data = Reference(ws1, min_col=2, min_row=11, max_row=17)
cats = Reference(ws1, min_col=1, min_row=12, max_row=17)
chart.add_data(data, titles_from_data=True)
chart.set_categories(cats)
chart.legend = None
ws1.add_chart(chart, "H4")

# 时间节点表（第20行区块标题，21表头，22-25数据）
ws1.merge_cells("A20:F20")
c = ws1.cell(20, 1, "关键时间节点"); c.font = F_SECT; c.fill = FILL_LIGHT; c.alignment = AL_L
for j, h in enumerate(["事项", "日期", "说明"], 1):
    cc = ws1.cell(21, j, h); cc.font = F_HEAD; cc.fill = FILL_HEAD; cc.alignment = AL_C; cc.border = BORDER
for i, row in enumerate(time_rows, 22):
    for j, v in enumerate(row, 1):
        cc = ws1.cell(i, j, v); cc.font = F_BODY; cc.border = BORDER; cc.alignment = AL_L
    ws1.merge_cells(start_row=i, start_column=3, end_row=i, end_column=6)

for col, w in zip("ABCDEF", [22, 12, 16, 16, 22, 30]):
    ws1.column_dimensions[col].width = w

wb.save("D:/Project/docs/省赛与国赛对照分析.xlsx")
print("SAVED: D:/Project/docs/省赛与国赛对照分析.xlsx")
print("SHEETS:", wb.sheetnames)
