#!/usr/bin/env python3
"""
Clean product data and generate self-contained HTML web page
for browsing and searching available structured deposit products.
Features: series overview, K-V structured data, multi-filter, PDF import.
"""

import json
import re
import os

PROJECT_DIR = r"f:\claude-code-project\2026\汇丰中国结构性存款产品项目"
INPUT_JSON = os.path.join(PROJECT_DIR, "products_data.json")
OUTPUT_HTML = os.path.join(PROJECT_DIR, "index.html")

SERIES_OVERVIEWS = {
    "盈转动": (
        "盈转灵动系列为短期结构性存款产品（6个月），提供到期90%本金保障。"
        "产品挂钩于一篮子股票中表现最差者（如英伟达、台积电等），每月观察一次。"
        "若任一估值日挂钩标的表现达到或超过自动赎回触发水平（约103%），产品提前自动赎回并支付累计票息。"
        "若观察期内触发下限事件（约72%）且最终表现不佳，投资者可能损失最高10%本金。"
        "适合寻求短期投资、可接受有限本金风险的平衡型及以上投资者。"
    ),
    "汇视环球": (
        "汇视环球系列为中长期结构性存款产品（2年期），提供到期100%本金保障。"
        "产品挂钩于单一指数（如香港恒生指数），每3个月估值一次，每满1年进行触发观察。"
        "若某触发估值日表现达到或超过触发水平（约113%），则获得固定触发票息；"
        "否则收益取决于所有估值日平均表现率乘以参与率（最低0.10%），分享指数上涨潜力。"
        "产品设有每月提前赎回窗口，但提前赎回不保本。适合稳健型投资者进行中长期配置。"
    ),
    "邓普顿系列": (
        "创熠系列（邓普顿系列）为中期结构性存款产品（1.5年期），采用每日鲨鱼鳍结构，提供到期100%本金保障。"
        "产品挂钩于单只美股（如Alphabet/谷歌），每个交易日均为触发观察日。"
        "若任一交易日表现达到或超过触发水平（约126%），则获得固定触发票息；"
        "否则收益为参与率×（最后估值日表现−100%），最低为0。"
        "每日观察机制提高了触发概率，但触发水平设置较高。适合稳健型、看好挂钩个股的投资者。"
    ),
    "汇利系列": (
        "丰瑞系列（汇利系列）为私人银行专属结构性存款产品，风险等级R5（最高风险），不设本金保障。"
        "产品为两阶段结构：阶段A为1年期，每月估值并支付票息，设有自动赎回和下限触发机制。"
        "若阶段A未自动赎回且触发下限事件且最终表现低于转换执行水平，则自动转换为阶段B——"
        "额外1年期挂钩阶段A中表现最差标的，最终赎回额取决于该标的后续表现，可能面临重大本金损失。"
        "最低投资额300万人民币，仅适合激进型高净值投资者（合格投资者）。"
    ),
    "汇利系列 - 保本可转换": (
        "丰瑞系列定制款（汇利系列-保本可转换）为私人银行专属结构性存款产品，风险等级R5（最高风险），不设本金保障。"
        "产品结构与汇利系列类似：阶段A为1年期，每月估值并支付较高票息，设有自动赎回和下限触发机制。"
        "若阶段A触发下限事件且最终表现低于转换执行水平，则自动转换为阶段B——"
        "额外1年期挂钩阶段A中表现最差标的。与汇利系列的区别在于定制化的触发水平和票息参数。"
        "最低投资额300万人民币，仅适合激进型高净值投资者（合格投资者）。"
    ),
}

# Fields to keep in K-V display
KEEP_FIELD_PREFIXES = [
    "产品名称及产品期次", "产品类型及目标", "产品说明",
    "投资期", "投资及投资回报货币", "投资货币",
    "销售期", "冷静期", "最低投资本金额", "最低投资本金",
    "到期最低人民币本金保障", "到期最低", "本金保障",
    "执行日", "交易日", "起始日", "到期日",
    "费用及收费", "费用与收费说明", "费用与收费",
    "挂钩标的", "篮子",
    "观察期",
    "估值日", "触发估值日", "最后估值日", "估值日与支付日",
    "自动赎回触发水平", "自动赎回事件", "自动赎回日", "自动赎回结算日", "自动赎回额",
    "下限触发事件", "下限触发水平",
    "触发事件", "触发水平",
    "红利", "票息水平", "票息支付日", "票息",
    "参与率", "触发票息",
    "表现水平", "表现值", "平均表现率",
    "最初价格", "最终价格",
    "到期日赎回额", "表现率",
    "自动转换", "转换执行价格", "转换执行水平",
    "产品阶段A", "产品阶段B",
    "提前赎回",
    "营业日", "参考货币", "人民币汇率",
]

# Fields to exclude (standard boilerplate)
EXCLUDE_FIELD_PREFIXES = [
    "产品提供者", "产品投向", "适合客户",
    "税务处理", "适用法律", "出售", "转让",
    "调整", "提前终止本产品", "中断日之影响",
    "估值时间", "收市价", "收市水平",
    "表现最差挂钩标的", "分红分派款项",
    "期初外汇汇率", "期末外汇汇率",
    "投资者提前赎回", "提前赎回通知日",
]


def clean_content(text):
    """Remove boilerplate/legal language, keep structured product info."""
    # Trim to start from 一产品概述
    start_markers = ['一产品概述', '产品概述', '一、产品概述']
    for marker in start_markers:
        idx = text.find(marker)
        if idx > 0:
            text = text[idx:]
            break

    # Cut off at 情景分析
    cut_markers = ['三情景分析', '情景分析', '四信息披露', '五风险揭示书']
    for marker in cut_markers:
        idx = text.find(marker)
        if idx > 0:
            text = text[:idx]
            break

    # Remove page headers / version identifiers
    text = re.sub(r'^附件编号[：:].*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'^V\d+\.\d+\s+\w+\d*\s*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'^[A-Z]{2,}\d{4}[A-Z]\d{3,}[A-Z]?\s*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'^AGUOTSCN.*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\d+\s*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'^版本号[：:]?\s*\S+\s*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'^版本号\S+\s*$', '', text, flags=re.MULTILINE)

    # Remove legal/disclaimer boilerplate blocks
    boilerplate_patterns = [
        r'本附件应当与以下文件一起阅读[\s\S]*?章则条款',
        r'就本附件中所描述的产品而言[\s\S]*?冲突或不一致之处',
        r'银行保留权利[于在].*?冻结。',
        r'除非本文件中另有其他明确约定[\s\S]*?赎回本产品。',
        r'银行不会就任何人士使用本文[\s\S]*?损失负责。',
        r'本文所载资料仅供受文者参阅[\s\S]*?发放',
        r'银行、其关联公司[\s\S]*?向您提供的回报。',
        r'^[一二三四五六七八九十]、.*?郑重提示[\s\S]*?(?=\n[一二三四五六七八九十]、|\Z)',
        r'^[一二三四五六七八九十]、.*?不作公开传阅[\s\S]*?(?=\n[一二三四五六七八九十]、|\Z)',
    ]
    for pat in boilerplate_patterns:
        text = re.sub(pat, '', text)

    # Remove standalone legal reference lines
    legal_lines = [
        r'^.*一般章则条款.*$',
        r'^.*结构性存款产品条款.*$',
        r'^.*补充条款.*$',
        r'^.*章则条款.*$',
        r'^.*交易确认通知书.*$',
        r'^.*确认通知书.*$',
        r'^.*郑重提示.*$',
        r'^.*不作公开传阅.*$',
        r'^.*并不构成邀请.*$',
        r'^.*自行慎重作出投资决定.*$',
        r'^.*请仔细阅读.*信息披露.*$',
    ]
    for pat in legal_lines:
        text = re.sub(pat, '', text, flags=re.MULTILINE)

    # Remove 产品提供者 boilerplate
    text = re.sub(r'产品提供者[：:][\s\S]{20,300}?(?=\n\S+[：:]|\n\n\n|\Z)', '', text)

    # Collapse whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]{2,}', ' ', text)

    return text.strip()


def extract_kv_fields(text):
    """Extract key-value pairs from cleaned product content.
    Returns list of {key, value} dicts for structured display."""
    if not text:
        return []

    lines = text.split('\n')
    current_key = None
    current_value = []
    all_kvs = []

    for line in lines:
        stripped = line.strip()

        # Skip empty lines but save accumulated value
        if not stripped:
            if current_key and current_value:
                all_kvs.append((current_key, '\n'.join(current_value).strip()))
                current_key = None
                current_value = []
            continue

        # Check if this line starts a new K-V field
        # Field pattern: starts with Chinese text, has ：or :, content after
        match = re.match(r'(.+?)[：:]\s*(.*)', stripped)
        if match:
            potential_key = match.group(1).strip()
            # Only treat as new field if it looks like a field name (Chinese chars, not too long)
            if re.search(r'[一-鿿]', potential_key) and len(potential_key) < 40:
                # Save previous
                if current_key and current_value:
                    all_kvs.append((current_key, '\n'.join(current_value).strip()))
                current_key = potential_key
                current_value = [match.group(2)] if match.group(2).strip() else []
                continue

        # Continuation of previous value
        if current_key:
            current_value.append(stripped)

    # Save last field
    if current_key and current_value:
        all_kvs.append((current_key, '\n'.join(current_value).strip()))

    # Filter: keep important fields only
    result = []
    for key, val in all_kvs:
        # Skip excluded fields
        excluded = False
        for prefix in EXCLUDE_FIELD_PREFIXES:
            if key.startswith(prefix) or prefix in key:
                excluded = True
                break
        if excluded:
            continue

        # Check if should keep
        should_keep = False
        for prefix in KEEP_FIELD_PREFIXES:
            if key.startswith(prefix) or prefix in key:
                should_keep = True
                break

        if should_keep and val.strip():
            # Normalize key names
            clean_key = key.rstrip('：:').strip()
            # Merge duplicate keys by adding suffix
            existing_keys = [r['key'] for r in result]
            if clean_key in existing_keys:
                clean_key = clean_key + '（续）'

            result.append({
                'key': clean_key,
                'value': val.strip()
            })

    return result


def generate_html(products):
    """Generate the complete HTML page with embedded data and UI."""
    products_json = json.dumps(products, ensure_ascii=False)
    series_overviews_json = json.dumps(SERIES_OVERVIEWS, ensure_ascii=False)

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>汇丰中国结构性存款产品 - 可投资产品浏览</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js"></script>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif; background: #f5f6fa; color: #2d3436; }}
.header {{ background: linear-gradient(135deg, #db0011 0%, #a3000c 100%); color: white; padding: 16px 32px; display: flex; align-items: center; justify-content: space-between; }}
.header-left {{ display: flex; align-items: center; gap: 16px; }}
.header h1 {{ font-size: 20px; font-weight: 600; }}
.header .badge {{ background: rgba(255,255,255,0.2); padding: 6px 14px; border-radius: 20px; font-size: 13px; }}
.import-btn {{ background: white; color: #db0011; border: none; padding: 10px 20px; border-radius: 8px; font-size: 14px; font-weight: 600; cursor: pointer; display: flex; align-items: center; gap: 6px; transition: all 0.2s; }}
.import-btn:hover {{ background: #f0f0f0; transform: translateY(-1px); }}
.import-all-btn {{ background: rgba(255,255,255,0.15); color: white; border: 2px dashed rgba(255,255,255,0.4); }}
.import-all-btn:hover {{ background: rgba(255,255,255,0.25); border-color: white; }}
.import-progress {{ position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.5); z-index: 10000; display: none; align-items: center; justify-content: center; flex-direction: column; }}
.import-progress.show {{ display: flex; }}
.import-progress .card {{ background: white; border-radius: 16px; padding: 32px 40px; text-align: center; max-width: 500px; box-shadow: 0 20px 60px rgba(0,0,0,0.3); }}
.import-progress .spinner {{ width: 48px; height: 48px; border: 4px solid #f0f0f0; border-top: 4px solid #db0011; border-radius: 50%; animation: spin 1s linear infinite; margin: 0 auto 20px; }}
@keyframes spin {{ 0% {{ transform: rotate(0deg); }} 100% {{ transform: rotate(360deg); }} }}
.import-progress h3 {{ font-size: 18px; color: #2d3436; margin-bottom: 10px; }}
.import-progress p {{ font-size: 14px; color: #777; }}
.import-toast {{ position: fixed; top: 20px; right: 20px; padding: 14px 24px; border-radius: 10px; font-size: 14px; z-index: 9999; display: none; box-shadow: 0 4px 16px rgba(0,0,0,0.15); }}
.import-toast.success {{ background: #d4edda; color: #155724; }}
.import-toast.error {{ background: #f8d7da; color: #721c24; }}
.import-toast.show {{ display: block; animation: fadeInOut 3s forwards; }}
@keyframes fadeInOut {{ 0% {{ opacity:0; transform:translateY(-10px); }} 10% {{ opacity:1; transform:translateY(0); }} 80% {{ opacity:1; }} 100% {{ opacity:0; }} }}
.container {{ display: flex; height: calc(100vh - 72px); }}
.sidebar {{ width: 370px; min-width: 370px; background: white; border-right: 1px solid #e0e0e0; display: flex; flex-direction: column; }}
.search-box {{ padding: 16px; border-bottom: 1px solid #e0e0e0; }}
.search-box input {{ width: 100%; padding: 10px 14px; border: 2px solid #e0e0e0; border-radius: 8px; font-size: 14px; outline: none; transition: border-color 0.2s; }}
.search-box input:focus {{ border-color: #db0011; }}
.filter-bar {{ padding: 0 16px 10px; display: flex; gap: 6px; flex-wrap: wrap; }}
.filter-bar select {{ padding: 6px 8px; border: 1px solid #ddd; border-radius: 6px; font-size: 11px; background: white; max-width: 110px; }}
.product-list {{ flex: 1; overflow-y: auto; }}
.product-item {{ padding: 14px 20px; border-bottom: 1px solid #f0f0f0; cursor: pointer; transition: background 0.15s; }}
.product-item:hover {{ background: #fafafa; }}
.product-item.active {{ background: #fff5f5; border-left: 3px solid #db0011; }}
.product-item .code {{ font-size: 11px; color: #999; font-family: monospace; }}
.product-item .name {{ font-size: 13px; font-weight: 500; margin: 3px 0; color: #2d3436; line-height: 1.4; }}
.product-item .meta {{ font-size: 11px; color: #777; display: flex; gap: 10px; margin-top: 4px; }}
.product-item .meta span {{ display: flex; align-items: center; gap: 4px; }}
.risk-dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; }}
.risk-2 {{ background: #f9ca24; }}
.risk-3 {{ background: #f0932b; }}
.risk-5 {{ background: #eb4d4b; }}
.sales-tag {{ display: inline-block; padding: 2px 6px; border-radius: 4px; font-size: 10px; font-weight: 500; }}
.sales-active {{ background: #d4edda; color: #155724; }}
.sales-ending {{ background: #fff3cd; color: #856404; }}
.main {{ flex: 1; overflow-y: auto; padding: 28px 36px; }}
.main .empty {{ display: flex; align-items: center; justify-content: center; height: 100%; color: #bbb; font-size: 16px; }}
.product-detail {{ max-width: 960px; }}
.product-detail h2 {{ font-size: 22px; margin-bottom: 20px; color: #2d3436; }}
.info-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 14px; margin-bottom: 24px; }}
.info-card {{ background: white; border-radius: 10px; padding: 14px; border: 1px solid #eee; }}
.info-card .label {{ font-size: 11px; color: #999; margin-bottom: 4px; }}
.info-card .value {{ font-size: 14px; font-weight: 500; color: #2d3436; }}
.series-overview {{ background: linear-gradient(135deg, #fff5f5 0%, #fff 100%); border-radius: 10px; padding: 18px 22px; margin-bottom: 20px; border-left: 4px solid #db0011; }}
.series-overview h3 {{ font-size: 15px; color: #db0011; margin-bottom: 10px; }}
.series-overview p {{ font-size: 13px; line-height: 1.7; color: #555; }}
.pdf-link-bar {{ margin-bottom: 20px; }}
.pdf-link {{ display: inline-flex; align-items: center; gap: 6px; padding: 10px 18px; background: white; border: 1px solid #e0e0e0; border-radius: 8px; font-size: 13px; color: #555; text-decoration: none; transition: all 0.2s; }}
.pdf-link:hover {{ border-color: #db0011; color: #db0011; background: #fff5f5; }}
.kv-section {{ background: white; border-radius: 10px; margin-bottom: 20px; border: 1px solid #eee; overflow: hidden; }}
.kv-section h3 {{ font-size: 15px; padding: 16px 22px; color: #db0011; background: #fafafa; border-bottom: 2px solid #f0f0f0; }}
.kv-table {{ width: 100%; border-collapse: collapse; }}
.kv-table tr {{ border-bottom: 1px solid #f5f5f5; }}
.kv-table tr:last-child {{ border-bottom: none; }}
.kv-table td {{ padding: 12px 22px; font-size: 13px; line-height: 1.7; vertical-align: top; }}
.kv-table td.key {{ width: 180px; color: #777; font-weight: 500; white-space: nowrap; }}
.kv-table td.value {{ color: #2d3436; white-space: pre-wrap; word-break: break-all; }}
.kv-table tr:nth-child(even) {{ background: #fafafa; }}
.result-badge {{ display: inline-block; padding: 3px 10px; border-radius: 4px; font-size: 12px; background: #e8f5e9; color: #2e7d32; margin-left: 8px; }}
#importFileInput, #importAllInput {{ display: none; }}
</style>
</head>
<body>

<div class="header">
  <div class="header-left">
    <h1>汇丰中国结构性存款产品</h1>
    <span class="badge" id="productCount">-- 个可投资产品</span>
  </div>
  <button class="import-btn" onclick="document.getElementById('importFileInput').click()">
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
    导入PDF
  </button>
  <button class="import-btn import-all-btn" onclick="document.getElementById('importAllInput').click()">
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
    导入全量产品
  </button>
  <input type="file" id="importFileInput" accept=".pdf" onchange="handleFileImport(this)">
  <input type="file" id="importAllInput" accept=".pdf" onchange="handleImportAll(this)">
</div>

<div id="toast" class="import-toast"></div>

<div id="importProgress" class="import-progress">
  <div class="card">
    <div class="spinner"></div>
    <h3 id="progressTitle">正在导入全量产品...</h3>
    <p id="progressMsg">正在解析产品目录并下载产品PDF，请稍候</p>
  </div>
</div>

<div class="container">
  <div class="sidebar">
    <div class="search-box">
      <input type="text" id="searchInput" placeholder="搜索产品编号或名称..." oninput="filterProducts()">
    </div>
    <div class="filter-bar">
      <select id="riskFilter" onchange="filterProducts()">
        <option value="">全部风险等级</option>
        <option value="2">R2 (低至中度)</option>
        <option value="3">R3 (中度)</option>
        <option value="5">R5 (最高)</option>
      </select>
      <select id="seriesFilter" onchange="filterProducts()">
        <option value="">全部系列</option>
      </select>
      <select id="currencyFilter" onchange="filterProducts()">
        <option value="">全部币种</option>
      </select>
      <select id="minInvestmentFilter" onchange="filterProducts()">
        <option value="">全部最低投资额</option>
        <option value="0-200000">20万以下</option>
        <option value="200000-1000000">20万 - 100万</option>
        <option value="1000000-3000000">100万 - 300万</option>
        <option value="3000000-">300万以上</option>
      </select>
    </div>
    <div class="product-list" id="productList"></div>
  </div>
  <div class="main" id="mainContent">
    <div class="empty">← 请从左侧选择一个产品查看详情</div>
  </div>
</div>

<script>
pdfjsLib.GlobalWorkerOptions.workerSrc = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';

const PRODUCTS = {products_json};
const SERIES_OVERVIEWS = {series_overviews_json};

function getSalesStatus(salesEnd) {{
  if (!salesEnd) return {{ cls: '', text: '' }};
  const end = new Date(salesEnd);
  const now = new Date();
  const daysLeft = Math.ceil((end - now) / (1000 * 60 * 60 * 24));
  if (daysLeft <= 2) return {{ cls: 'sales-ending', text: '即将截止' }};
  if (daysLeft <= 7) return {{ cls: 'sales-active', text: daysLeft + '天后截止' }};
  return {{ cls: 'sales-active', text: '销售中' }};
}}

function getRiskLabel(level) {{
  const labels = {{ 1: 'R1', 2: 'R2', 3: 'R3', 5: 'R5' }};
  return labels[level] || 'R' + level;
}}

function parseMinInvestment(text) {{
  if (!text) return 0;
  const cleaned = text.replace(/[,，\\s]/g, '');
  const m = cleaned.match(/(\\d+(?:\\.\\d+)?)/);
  if (m) {{
    let val = parseFloat(m[1]);
    if (cleaned.includes('万')) val *= 10000;
    return val;
  }}
  return 0;
}}

function matchesMinInvestmentFilter(minInv, filterVal) {{
  if (!filterVal) return true;
  const num = parseMinInvestment(minInv);
  if (filterVal === '0-200000') return num < 200000;
  if (filterVal === '200000-1000000') return num >= 200000 && num < 1000000;
  if (filterVal === '1000000-3000000') return num >= 1000000 && num < 3000000;
  if (filterVal === '3000000-') return num >= 3000000;
  return true;
}}

function filterProducts() {{
  const query = document.getElementById('searchInput').value.toLowerCase();
  const riskLevel = document.getElementById('riskFilter').value;
  const series = document.getElementById('seriesFilter').value;
  const currency = document.getElementById('currencyFilter').value;
  const minInv = document.getElementById('minInvestmentFilter').value;

  const filtered = PRODUCTS.filter(p => {{
    if (query && !p.code.toLowerCase().includes(query) && !(p.name || '').toLowerCase().includes(query)) return false;
    if (riskLevel && p.risk_level && p.risk_level.level !== parseInt(riskLevel)) return false;
    if (series && p.series !== series) return false;
    if (currency && p.currency !== currency) return false;
    if (minInv && !matchesMinInvestmentFilter(p.min_investment, minInv)) return false;
    return true;
  }});

  renderProductList(filtered);
  document.getElementById('productCount').textContent = filtered.length + ' 个可投资产品';
}}

function renderProductList(products) {{
  const container = document.getElementById('productList');
  container.innerHTML = products.map(p => {{
    const sales = getSalesStatus(p.sales_end);
    const risk = p.risk_level || {{}};
    return `<div class="product-item" onclick="selectProduct('${{p.code}}')" id="item-${{p.code}}">
      <div class="code">${{p.code}} <span class="sales-tag ${{sales.cls}}">${{sales.text}}</span></div>
      <div class="name">${{(p.name || p.code).substring(0, 60)}}</div>
      <div class="meta">
        <span><span class="risk-dot risk-${{risk.level}}"></span> ${{getRiskLabel(risk.level)}}</span>
        <span>${{p.investment_period || '--'}}</span>
        <span>${{p.currency || '--'}}</span>
        <span>截止 ${{p.sales_end || '--'}}</span>
      </div>
    </div>`;
  }}).join('');
}}

function selectProduct(code) {{
  document.querySelectorAll('.product-item').forEach(el => el.classList.remove('active'));
  const item = document.getElementById('item-' + code);
  if (item) item.classList.add('active');

  const p = PRODUCTS.find(x => x.code === code);
  if (!p) return;

  const risk = p.risk_level || {{}};
  const sales = getSalesStatus(p.sales_end);
  const seriesOverview = SERIES_OVERVIEWS[p.series] || '';

  let html = `<div class="product-detail">
    <h2>${{p.name || p.code}} <span class="result-badge">${{sales.text}}</span></h2>
    <div class="info-grid">
      <div class="info-card"><div class="label">产品编号</div><div class="value" style="font-family:monospace">${{p.code}}</div></div>
      <div class="info-card"><div class="label">系列</div><div class="value">${{p.series || '--'}}</div></div>
      <div class="info-card"><div class="label">风险等级</div><div class="value">${{getRiskLabel(risk.level)}} — ${{risk.desc || '--'}}</div></div>
      <div class="info-card"><div class="label">投资期限</div><div class="value">${{p.investment_period || '--'}}</div></div>
      <div class="info-card"><div class="label">投资币种</div><div class="value">${{p.currency || '人民币'}}</div></div>
      <div class="info-card"><div class="label">销售截止日</div><div class="value">${{p.sales_end || '--'}}</div></div>
      <div class="info-card"><div class="label">起始日</div><div class="value">${{p.start_date || '--'}}</div></div>
      <div class="info-card"><div class="label">到期日</div><div class="value">${{p.maturity_date || '--'}}</div></div>
      <div class="info-card"><div class="label">最低投资额</div><div class="value">${{p.min_investment || '--'}}</div></div>
    </div>`;

  // Series overview
  if (seriesOverview) {{
    html += `<div class="series-overview">
      <h3>${{p.series}} — 系列概述</h3>
      <p>${{escapeHtml(seriesOverview)}}</p>
    </div>`;
  }}

  // PDF download link
  const pdfUrl = `https://www.hsbc.com.cn/investment-platform/internet/aoc-pdf/investments/SRBP/structured/${{p.code}}_PSP_CN.pdf`;
  html += `<div class="pdf-link-bar">
    <a href="${{pdfUrl}}" target="_blank" rel="noopener" class="pdf-link">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
      查看原始产品说明书 (PDF)
    </a>
  </div>`;

  // KV table
  const kvFields = p.kv_fields || [];
  if (kvFields.length > 0) {{
    html += `<div class="kv-section">
      <h3>产品参数详情</h3>
      <table class="kv-table">`;
    for (const kv of kvFields) {{
      html += `<tr><td class="key">${{escapeHtml(kv.key)}}</td><td class="value">${{escapeHtml(kv.value)}}</td></tr>`;
    }}
    html += `</table></div>`;
  }}

  html += '</div>';
  document.getElementById('mainContent').innerHTML = html;
  document.getElementById('mainContent').scrollTop = 0;
}}

function escapeHtml(text) {{
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}}

// === PDF Import Logic ===
function showToast(msg, type) {{
  const toast = document.getElementById('toast');
  toast.textContent = msg;
  toast.className = 'import-toast ' + type + ' show';
  setTimeout(() => toast.classList.remove('show'), 3000);
}}

// JS ports of Python extraction logic
function parseDateCN(text) {{
  let m = text.match(/(\\d{{4}})\\s*年\\s*(\\d{{1,2}})\\s*月\\s*(\\d{{1,2}})\\s*日/);
  if (m) return m[1] + '-' + m[2].padStart(2,'0') + '-' + m[3].padStart(2,'0');
  m = text.match(/(\\d{{4}})\\/(\\d{{2}})\\/(\\d{{2}})/);
  if (m) return m[1] + '-' + m[2] + '-' + m[3];
  return null;
}}

function extractSalesPeriod(text) {{
  let m = text.match(/销售期[：:]\\s*(?:.*?至)?\\s*(\\d{{4}})\\s*年\\s*(\\d{{1,2}})\\s*月\\s*(\\d{{1,2}})\\s*日/);
  if (m) return m[1] + '-' + m[2].padStart(2,'0') + '-' + m[3].padStart(2,'0');
  m = text.match(/至\\s*(\\d{{4}})\\s*年\\s*(\\d{{1,2}})\\s*月\\s*(\\d{{1,2}})\\s*日.*?(?:止|北京时间)/);
  if (m) return m[1] + '-' + m[2].padStart(2,'0') + '-' + m[3].padStart(2,'0');
  return null;
}}

function extractProductName(text) {{
  let m = text.match(/产品名称(?:及产品期次)?[：:]\\s*(.+?)(?:。|\\n|$)/);
  if (m && m[1].trim().length > 5) return m[1].trim().replace(/\\s+/g, ' ');
  return null;
}}

function extractRiskLevel(text) {{
  let m = text.match(/产品风险水平[：:]\\s*(\\d+)\\s*[（(]([^）)]+)[）)]/);
  if (m) return {{ level: parseInt(m[1]), desc: m[2] }};
  return null;
}}

function extractInvestmentPeriod(text) {{
  let m = text.match(/投资期[：:]\\s*(.+?)(?:\\n|$)/);
  if (m) return m[1].trim();
  return null;
}}

function extractCurrency(text) {{
  let m = text.match(/(?:投资(?:及投资回报)?货币|投资货币)[：:]\\s*(.+?)(?:\\n|$)/);
  if (m) return m[1].trim();
  return null;
}}

function extractMinInvestment(text) {{
  let m = text.match(/最低投资本?金额?[：:]\\s*(.+?)(?:\\n|$)/);
  if (m) return m[1].trim();
  return null;
}}

function extractDates(text) {{
  let start = null, end = null;
  let m = text.match(/起始日[：:]\\s*(.+?)(?:\\n|$)/);
  if (m) start = parseDateCN(m[1]);
  m = text.match(/到期日[：:]\\s*(.+?)(?:\\n|$)/);
  if (m) {{
    end = parseDateCN(m[1]);
    if (!end) {{
      let dm = m[1].match(/(\\d{{4}})\\s*年\\s*(\\d{{1,2}})\\s*月\\s*(\\d{{1,2}})\\s*日/);
      if (dm) end = dm[1] + '-' + dm[2].padStart(2,'0') + '-' + dm[3].padStart(2,'0');
    }}
  }}
  return [start, end];
}}

function determineSeries(code) {{
  if (code.startsWith('AG')) return '汇视环球';
  if (code.startsWith('ELI') && code.includes('TM')) return '汇利系列 - 保本可转换';
  if (code.startsWith('ELI') && (code.includes('NP') || code.includes('PM'))) return '汇利系列';
  if (code.startsWith('ELI')) return '汇利系列';
  if (code.startsWith('AC')) return '盈转动';
  if (code.startsWith('DS')) return '邓普顿系列';
  if (code.startsWith('GRP')) return '盈+系列';
  if (code.startsWith('CS')) return '结构性存款';
  if (code.startsWith('MA')) return '宏系列';
  if (code.startsWith('TW')) return '天汇系列';
  return '其他';
}}

function cleanImportedContent(text) {{
  // Trim to 一产品概述
  const markers = ['一产品概述', '产品概述', '一、产品概述'];
  for (const m of markers) {{
    const idx = text.indexOf(m);
    if (idx > 0) {{ text = text.substring(idx); break; }}
  }}
  // Cut off at 情景分析 or 信息披露
  const cutMarkers = ['三情景分析', '情景分析', '四信息披露', '五风险揭示书'];
  for (const m of cutMarkers) {{
    const idx = text.indexOf(m);
    if (idx > 0) {{ text = text.substring(0, idx); break; }}
  }}
  // Remove page headers
  text = text.replace(/^版本号[：:]?\\s*\\S+\\s*$/gm, '');
  text = text.replace(/^附件编号[：:].*$/gm, '');
  text = text.replace(/^V\\d+\\.\\d+\\s+\\w+\\d*\\s*$/gm, '');
  // Collapse whitespace
  text = text.replace(/\\n{{3,}}/g, '\\n\\n');
  return text.trim();
}}

// Client-side KV extraction (mirrors Python extract_kv_fields)
const EXCLUDE_FIELD_PREFIXES_JS = [
  '产品提供者', '产品投向', '适合客户',
  '税务处理', '适用法律', '出售', '转让',
  '调整', '提前终止', '中断日之影响',
  '估值时间', '收市价', '收市水平',
  '表现最差挂钩标的', '分红分派款项',
  '期初外汇汇率', '期末外汇汇率',
  '投资者提前赎回', '提前赎回通知日'
];
const KEEP_FIELD_PREFIXES_JS = [
  '产品名称及产品期次', '产品类型及目标', '产品说明',
  '投资期', '投资及投资回报货币', '投资货币',
  '销售期', '冷静期', '最低投资本金额', '最低投资本金',
  '到期最低人民币本金保障', '到期最低', '本金保障',
  '执行日', '交易日', '起始日', '到期日',
  '费用及收费', '费用与收费说明', '费用与收费',
  '挂钩标的', '篮子',
  '观察期', '估值日', '触发估值日', '最后估值日', '估值日与支付日',
  '自动赎回触发水平', '自动赎回事件', '自动赎回日', '自动赎回结算日', '自动赎回额',
  '下限触发事件', '下限触发水平',
  '触发事件', '触发水平',
  '红利', '票息水平', '票息支付日', '票息',
  '参与率', '触发票息',
  '表现水平', '表现值', '平均表现率',
  '最初价格', '最终价格',
  '到期日赎回额', '表现率',
  '自动转换', '转换执行价格', '转换执行水平',
  '提前赎回',
  '营业日', '参考货币', '人民币汇率'
];

function extractKVFieldsFromText(text) {{
  if (!text) return [];
  const lines = text.split('\\n');
  let currentKey = null;
  let currentValue = [];
  const allKVs = [];

  for (const line of lines) {{
    const stripped = line.trim();
    if (!stripped) {{
      if (currentKey && currentValue.length > 0) {{
        allKVs.push([currentKey, currentValue.join('\\n').trim()]);
        currentKey = null;
        currentValue = [];
      }}
      continue;
    }}
    const match = stripped.match(/^(.+?)[：:]\\s*(.*)/);
    if (match) {{
      const potentialKey = match[1].trim();
      if (/[\\u4e00-\\u9fff]/.test(potentialKey) && potentialKey.length < 40) {{
        if (currentKey && currentValue.length > 0) {{
          allKVs.push([currentKey, currentValue.join('\\n').trim()]);
        }}
        currentKey = potentialKey;
        currentValue = match[2].trim() ? [match[2].trim()] : [];
        continue;
      }}
    }}
    if (currentKey) {{
      currentValue.push(stripped);
    }}
  }}
  if (currentKey && currentValue.length > 0) {{
    allKVs.push([currentKey, currentValue.join('\\n').trim()]);
  }}

  const result = [];
  const existingKeys = new Set();
  for (const [key, val] of allKVs) {{
    if (!val.trim()) continue;
    let excluded = false;
    for (const prefix of EXCLUDE_FIELD_PREFIXES_JS) {{
      if (key.startsWith(prefix) || key.includes(prefix)) {{ excluded = true; break; }}
    }}
    if (excluded) continue;
    let shouldKeep = false;
    for (const prefix of KEEP_FIELD_PREFIXES_JS) {{
      if (key.startsWith(prefix) || key.includes(prefix)) {{ shouldKeep = true; break; }}
    }}
    if (shouldKeep) {{
      let cleanKey = key.replace(/[：:]\\s*$/, '').trim();
      if (existingKeys.has(cleanKey)) cleanKey = cleanKey + '（续）';
      existingKeys.add(cleanKey);
      result.push({{ key: cleanKey, value: val.trim() }});
    }}
  }}
  return result;
}}

async function handleFileImport(input) {{
  const file = input.files[0];
  if (!file) return;

  if (!file.name.toLowerCase().endsWith('.pdf')) {{
    showToast('请选择PDF文件', 'error');
    input.value = '';
    return;
  }}

  try {{
    const arrayBuffer = await file.arrayBuffer();
    const pdf = await pdfjsLib.getDocument({{ data: arrayBuffer }}).promise;
    let fullText = '';
    for (let i = 1; i <= pdf.numPages; i++) {{
      const page = await pdf.getPage(i);
      const content = await page.getTextContent();
      const pageText = content.items.map(item => item.str).join(' ');
      fullText += pageText + '\\n';
    }}

    if (!fullText.trim()) {{
      showToast('PDF无法提取文本内容', 'error');
      input.value = '';
      return;
    }}

    // Extract product code from filename
    const code = file.name.replace(/_PSP_CN\\.pdf$/i, '').replace(/\\.pdf$/i, '');

    // Extract metadata
    const name = extractProductName(fullText);
    const risk = extractRiskLevel(fullText);
    const salesEnd = extractSalesPeriod(fullText);
    const [startDate, maturityDate] = extractDates(fullText);
    const period = extractInvestmentPeriod(fullText);
    const currency = extractCurrency(fullText);
    const minInv = extractMinInvestment(fullText);
    const series = determineSeries(code);
    const cleanedContent = cleanImportedContent(fullText);
    const kvFields = extractKVFieldsFromText(cleanedContent);

    // Check if product already exists
    if (PRODUCTS.find(p => p.code === code)) {{
      showToast('产品 ' + code + ' 已存在，已跳过导入', 'error');
      input.value = '';
      return;
    }}

    // Check sales period
    const today = new Date().toISOString().split('T')[0];
    const isAvailable = salesEnd && salesEnd >= today;

    if (!isAvailable) {{
      showToast('产品 ' + code + ' 销售期已结束 (' + salesEnd + ')，不可导入', 'error');
      input.value = '';
      return;
    }}

    const newProduct = {{
      code: code,
      name: name || code,
      series: series,
      risk_level: risk,
      sales_end: salesEnd,
      start_date: startDate,
      maturity_date: maturityDate,
      investment_period: period,
      currency: currency || '人民币',
      min_investment: minInv,
      content: cleanedContent,
      kv_fields: kvFields,
      is_available: true
    }};

    PRODUCTS.push(newProduct);
    PRODUCTS.sort((a, b) => (a.sales_end || '9999').localeCompare(b.sales_end || '9999'));

    // Refresh filters
    refreshFilters();
    renderProductList(PRODUCTS);
    document.getElementById('productCount').textContent = PRODUCTS.length + ' 个可投资产品';

    showToast('成功导入: ' + code + ' - ' + (name || code), 'success');
  }} catch (e) {{
    console.error(e);
    showToast('导入失败: ' + e.message, 'error');
  }}

  input.value = '';
}}

// === Full Product Import ===
async function handleImportAll(input) {{
  const file = input.files[0];
  if (!file) return;

  if (!file.name.toLowerCase().endsWith('.pdf')) {{
    showToast('请选择PDF文件', 'error');
    input.value = '';
    return;
  }}

  // Try server API first
  const API_URL = window.location.origin + '/api/import-all';
  const progress = document.getElementById('importProgress');
  const titleEl = document.getElementById('progressTitle');
  const msgEl = document.getElementById('progressMsg');

  try {{
    // Show progress
    progress.classList.add('show');
    titleEl.textContent = '正在导入全量产品...';
    msgEl.textContent = '正在上传产品目录并解析，请稍候（可能需要几分钟）';

    const formData = new FormData();
    formData.append('file', file);

    const resp = await fetch(API_URL, {{ method: 'POST', body: formData }});
    const result = await resp.json();

    progress.classList.remove('show');

    if (result.error) {{
      showToast('导入失败: ' + result.error, 'error');
    }} else {{
      showToast(result.message || '导入完成', 'success');
      // Reload the page to get fresh data
      setTimeout(() => location.reload(), 1500);
    }}
  }} catch (e) {{
    progress.classList.remove('show');
    // Server not available, show instructions
    showToast('无法连接到服务器。请运行: python server.py 然后刷新页面', 'error');
    console.error('Server connection failed:', e);
  }}

  input.value = '';
}}

function refreshFilters() {{
  // Refresh series filter
  const seriesSet = new Set(PRODUCTS.map(p => p.series).filter(Boolean));
  const seriesSel = document.getElementById('seriesFilter');
  const currentSeries = seriesSel.value;
  seriesSel.innerHTML = '<option value="">全部系列</option>';
  seriesSet.forEach(s => {{
    const opt = document.createElement('option');
    opt.value = s;
    opt.textContent = s;
    seriesSel.appendChild(opt);
  }});
  seriesSel.value = currentSeries;

  // Refresh currency filter
  const currencySet = new Set(PRODUCTS.map(p => p.currency).filter(Boolean));
  const currencySel = document.getElementById('currencyFilter');
  const currentCurrency = currencySel.value;
  currencySel.innerHTML = '<option value="">全部币种</option>';
  currencySet.forEach(c => {{
    const opt = document.createElement('option');
    opt.value = c;
    opt.textContent = c;
    currencySel.appendChild(opt);
  }});
  currencySel.value = currentCurrency;
}}

// Initialize
(function() {{
  refreshFilters();
  renderProductList(PRODUCTS);
  document.getElementById('productCount').textContent = PRODUCTS.length + ' 个可投资产品';
}})();
</script>

</body>
</html>'''

    with open(OUTPUT_HTML, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f"Generated: {OUTPUT_HTML}")
    print(f"Products included: {len(products)}")

    size_kb = os.path.getsize(OUTPUT_HTML) / 1024
    print(f"File size: {size_kb:.0f} KB")


def main():
    with open(INPUT_JSON, 'r', encoding='utf-8') as f:
        data = json.load(f)

    available = [p for p in data['products'] if p.get('is_available')]

    # Process each product: clean content + extract KV fields
    for p in available:
        p['content'] = clean_content(p.get('content', ''))
        p['kv_fields'] = extract_kv_fields(p['content'])
        if len(p['content']) < 200:
            p['content'] = ''

    available.sort(key=lambda p: p.get('sales_end', '9999'))

    print(f"Available products: {len(available)}")
    for p in available:
        kv_count = len(p.get('kv_fields', []))
        print(f"  {p['code']:<20} sales_end={p['sales_end']}  KVs={kv_count}")

    generate_html(available)


if __name__ == '__main__':
    main()
