#!/usr/bin/env python3
"""
Extract key data from all HSBC structured deposit product PDFs.
- Extract metadata: product name, code, sales period, dates, risk level, etc.
- Extract useful content: product overview, mechanics, scenario analysis
- Strip legal boilerplate (contract terms, risk disclosures, disclaimers)
- Save to products_data.json for the web frontend
"""

import PyPDF2
import re
import os
import json
from datetime import date, datetime

TODAY = date.today()
PRODUCTS_DIR = r"f:\claude-code-project\2026\汇丰中国结构性存款产品项目\products"
OUTPUT_JSON = r"f:\claude-code-project\2026\汇丰中国结构性存款产品项目\products_data.json"


def parse_date_cn(text):
    """Parse Chinese date formats to date object."""
    # "2026年05月25日"
    m = re.search(r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', text)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    # "2026/05/25"
    m = re.search(r'(\d{4})/(\d{2})/(\d{2})', text)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def extract_sales_period(text):
    """Extract sales period end date from text."""
    # Pattern: "销售期： ... 至YYYY年MM月DD日..."
    m = re.search(r'销售期[：:]\s*(?:.*?至)?\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', text)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    # Pattern: "至YYYY年MM月DD日的北京时间"
    m = re.search(r'至\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日.*?(?:止|北京时间)', text)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def extract_product_name(text):
    """Extract product name from text."""
    # "汇视环球 - 两年期人民币结构性存款产品055款（第23期）"
    patterns = [
        r'产品名称(?:及产品期次)?[：:]\s*(.+?)(?:。|\n|$)',
        r'(汇\s*[^\n]{2,60}?(?:款|期)[^\n]{0,20}?(?:\)|）))',
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            name = m.group(1).strip()
            # Clean up
            name = re.sub(r'\s+', ' ', name)
            if len(name) > 5:
                return name
    # Fallback: look at the first meaningful line
    return None


def extract_risk_level(text):
    """Extract risk level from text."""
    # "产品风险水平：2(低至中度风险)" or "产品风险水平：5(最高风险)"
    m = re.search(r'产品风险水平[：:]\s*(\d+)\s*[（(]([^）)]+)[）)]', text)
    if m:
        return {'level': int(m.group(1)), 'desc': m.group(2)}
    return None


def extract_investment_period(text):
    """Extract investment period."""
    m = re.search(r'投资期[：:]\s*(.+?)(?:\n|$)', text)
    if m:
        return m.group(1).strip()
    return None


def extract_currency(text):
    """Extract investment currency."""
    m = re.search(r'(?:投资(?:及投资回报)?货币|投资货币)[：:]\s*(.+?)(?:\n|$)', text)
    if m:
        return m.group(1).strip()
    return None


def extract_min_investment(text):
    """Extract minimum investment amount."""
    m = re.search(r'最低投资本?金额?[：:]\s*(.+?)(?:\n|$)', text)
    if m:
        return m.group(1).strip()
    return None


def extract_dates(text):
    """Extract start date and maturity date."""
    start = None
    end = None
    # 起始日： 2026年05月29日
    m = re.search(r'起始日[：:]\s*(.+?)(?:\n|$)', text)
    if m:
        start = parse_date_cn(m.group(1))
    # 到期日：
    m = re.search(r'到期日[：:]\s*(.+?)(?:\n|$)', text)
    if m:
        end = parse_date_cn(m.group(1))
        if not end:
            # "最后估值日期过后的第5个营业日；到期日预计将为2028年06月06日左右"
            dm = re.search(r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', m.group(1))
            if dm:
                end = date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
    return start, end


def is_boilerplate_page(text):
    """Check if page is primarily legal boilerplate to discard."""
    boilerplate_markers = [
        '一般章则条款',
        '结构性存款产品条款',
        '风险揭示书',
        '信息披露',
        '法律禁止',
        '司法管辖区',
        '不得复制或以其它方式发放',
    ]
    # Check if page starts with or is dominated by boilerplate
    count = sum(1 for m in boilerplate_markers if m in text)
    return count >= 2


def is_section_header(line):
    """Check if a line is a major section header."""
    headers = [
        '产品概述', '指数挂钩', '证券挂钩', '情景分析', '挂钩标的历史表现',
        '适用于产品阶段', '补充条款附件', '风险揭示书', '信息披露',
        '重要提示', '产品说明', '费用与收费',
    ]
    for h in headers:
        if h in line and len(line.strip()) < 60:
            return True, h
    return False, ''


def extract_pdf_data(filepath):
    """Extract all useful data from a product PDF."""
    try:
        reader = PyPDF2.PdfReader(filepath)
    except Exception:
        return None

    full_text = ''
    page_texts = []

    for page in reader.pages:
        try:
            t = page.extract_text()
        except Exception:
            t = ''
        if t:
            full_text += t + '\n'
            page_texts.append(t)

    if not full_text.strip():
        return None

    # Extract metadata
    code = os.path.basename(filepath).replace('_PSP_CN.pdf', '')

    name = extract_product_name(full_text)
    risk = extract_risk_level(full_text)
    sales_end = extract_sales_period(full_text)
    start_d, end_d = extract_dates(full_text)
    period = extract_investment_period(full_text)
    currency = extract_currency(full_text)
    min_inv = extract_min_investment(full_text)

    # Extract useful content: from 产品概述 to before 风险揭示书
    useful_pages = []
    in_useful = False
    for pt in page_texts:
        # Start capturing at 产品概述
        if '产品概述' in pt and len(pt) > 100:
            in_useful = True
        # Stop at 风险揭示书
        if '风险揭示书' in pt and len(pt) < 200:
            break
        if in_useful:
            # Still filter out pure boilerplate pages
            if not is_boilerplate_page(pt):
                useful_pages.append(pt)

    # Join useful pages, clean up
    useful_text = '\n'.join(useful_pages)

    # Strip repeated header/footer lines
    # Remove lines that are just page numbers, dates, reference IDs
    useful_text = re.sub(r'^\d+\s*$', '', useful_text, flags=re.MULTILINE)
    useful_text = re.sub(r'^V\d+\.\d+\s+\w+\d*\s*$', '', useful_text, flags=re.MULTILINE)
    useful_text = re.sub(r'^附件编号：.*$', '', useful_text, flags=re.MULTILINE)
    useful_text = re.sub(r'^AGUOTSCN.*$', '', useful_text, flags=re.MULTILINE)

    # Remove repetitive header lines (product name + risk level on each page)
    useful_text = re.sub(
        r'^(?:附件编号|汇丰银行).*?(?:产品风险水平|本产品说明书).*?$',
        '', useful_text, flags=re.MULTILINE
    )

    # Collapse multiple blank lines
    useful_text = re.sub(r'\n{3,}', '\n\n', useful_text)

    # Try to determine product series for categorization
    series = '其他'
    if code.startswith('AG'):
        series = '汇视环球'
    elif code.startswith('ELI') and ('TM' in code):
        series = '汇利系列 - 保本可转换'
    elif code.startswith('ELI') and ('NP' in code or 'PM' in code):
        series = '汇利系列'
    elif code.startswith('ELI'):
        series = '汇利系列'
    elif code.startswith('AC'):
        series = '盈转动'
    elif code.startswith('DS'):
        series = '邓普顿系列'
    elif code.startswith('GRP'):
        series = '盈+系列'
    elif code.startswith('CS'):
        series = '结构性存款'
    elif code.startswith('MA'):
        series = '宏系列'
    elif code.startswith('TW'):
        series = '天汇系列'

    return {
        'code': code,
        'name': name or code,
        'series': series,
        'risk_level': risk,
        'sales_end': sales_end.isoformat() if sales_end else None,
        'start_date': start_d.isoformat() if start_d else None,
        'maturity_date': end_d.isoformat() if end_d else None,
        'investment_period': period,
        'currency': currency or '人民币',
        'min_investment': min_inv,
        'content': useful_text.strip(),
        'is_available': sales_end and sales_end >= TODAY
    }


def main():
    print(f"Processing PDFs in: {PRODUCTS_DIR}")
    print(f"Today: {TODAY}")

    pdf_files = sorted([
        os.path.relpath(os.path.join(root, f), PRODUCTS_DIR)
        for root, dirs, files in os.walk(PRODUCTS_DIR)
        for f in files if f.endswith('.pdf')
    ])
    print(f"Found {len(pdf_files)} PDF files")

    products = []
    available = []
    unavailable = []
    errors = []

    for i, f in enumerate(pdf_files):
        if (i + 1) % 50 == 0:
            print(f"  Processing {i+1}/{len(pdf_files)}...")

        filepath = os.path.join(PRODUCTS_DIR, f)
        data = extract_pdf_data(filepath)

        if data:
            products.append(data)
            if data['is_available']:
                available.append(data)
            else:
                unavailable.append(data)
        else:
            errors.append(f)

    print(f"\nResults:")
    print(f"  Total processed: {len(products)}")
    print(f"  Available (sales period not ended): {len(available)}")
    print(f"  Unavailable (sales period ended): {len(unavailable)}")
    print(f"  Errors: {len(errors)}")

    # Save all data
    output = {
        'generated': TODAY.isoformat(),
        'total': len(products),
        'available': len(available),
        'unavailable': len(unavailable),
        'products': products
    }

    with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\nData saved to: {OUTPUT_JSON}")
    print(f"File size: {os.path.getsize(OUTPUT_JSON) / (1024*1024):.1f} MB")

    # Print unavailable products summary
    if unavailable:
        print(f"\nUnavailable products (sales ended, will be deleted):")
        for p in sorted(unavailable, key=lambda x: x.get('sales_end', '')):
            print(f"  {p['code']:<20} sales_end={p['sales_end']}  name={p.get('name', 'N/A')[:50]}")

    # Delete unavailable PDFs
    if unavailable:
        print(f"\nDeleting {len(unavailable)} unavailable product PDFs...")
        deleted = 0
        for p in unavailable:
            # Search in all currency subdirectories
            for root, dirs, files in os.walk(PRODUCTS_DIR):
                filename = f"{p['code']}_PSP_CN.pdf"
                if filename in files:
                    filepath = os.path.join(root, filename)
                    os.remove(filepath)
                    deleted += 1
                    break
        print(f"Deleted {deleted} PDFs")

    return output


if __name__ == '__main__':
    main()
