#!/usr/bin/env python3
"""
Full pipeline: master PDF -> filter by maturity -> classify by currency -> download ->
extract sales period -> filter -> update products_data.json -> rebuild index.html

Steps:
1. Parse the master product catalog PDF (product.pdf)
2. Filter: keep products where maturity_date > today
3. Group by currency, create subdirectories under products/
4. Download individual product PDFs into respective currency directories
5. For each downloaded PDF, extract sales period and other metadata
6. Filter: keep products where sales_end >= today (is_available)
7. Save all data to products_data.json
8. Regenerate index.html
"""

import PyPDF2
import re
import os
import json
import urllib.request
import urllib.error
import time
from datetime import date, datetime
from pathlib import Path

TODAY = date.today()
PROJECT_DIR = Path(r"f:\claude-code-project\2026\汇丰中国结构性存款产品项目")
PRODUCTS_DIR = PROJECT_DIR / "products"
CATALOG_PDF = PROJECT_DIR / "product.pdf"
OUTPUT_JSON = PROJECT_DIR / "products_data.json"
INDEX_HTML = PROJECT_DIR / "index.html"

PDF_URL_TEMPLATE = (
    "https://www.hsbc.com.cn/investment-platform/internet/"
    "aoc-pdf/investments/SRBP/structured/{code}_PSP_CN.pdf"
)

CURRENCY_MAP = {
    "人民币": "人民币",
    "美元": "美元",
    "澳元": "澳元",
    "英镑": "英镑",
    "欧元": "欧元",
    "港币": "港币",
}


def parse_master_catalog(pdf_path):
    """Parse the master product catalog PDF.
    Returns list of dicts with: code, name, currency, start_date, maturity_date,
    duration_months, risk_level.
    """
    print(f"Reading master catalog: {pdf_path}")
    reader = PyPDF2.PdfReader(str(pdf_path))
    products = []

    for page in reader.pages:
        text = page.extract_text()
        if not text:
            continue
        lines = text.strip().split('\n')
        for line in lines:
            line = line.strip()
            if not line or '产品代码' in line or '产品名称' in line:
                continue
            # Parse fixed-width columns
            # Format: code | name | currency | YYYY/MM/DD | YYYY/MM/DD | duration | risk
            parts = line.split()
            if len(parts) < 6:
                continue

            code = parts[0]
            # Risk level is the last part
            risk_level = None
            if parts[-1].isdigit():
                risk_level = int(parts[-1])
                parts = parts[:-1]

            # Duration (months) is now the last part
            duration_months = None
            if parts[-1].isdigit():
                duration_months = int(parts[-1])
                parts = parts[:-1]

            # Maturity date is now the last part (YYYY/MM/DD)
            maturity_str = parts[-1] if parts else ''
            maturity_date = parse_date(maturity_str)
            if maturity_date:
                parts = parts[:-1]

            # Start date is now the last part (YYYY/MM/DD)
            start_str = parts[-1] if parts else ''
            start_date = parse_date(start_str)
            if start_date:
                parts = parts[:-1]

            # Currency is now the last meaningful part
            currency = None
            if parts:
                last = parts[-1]
                for cn_name in CURRENCY_MAP:
                    if cn_name in last:
                        currency = CURRENCY_MAP[cn_name]
                        parts = parts[:-1]
                        break
                if currency is None:
                    # Check if the last part looks like a currency
                    if len(last) <= 4 and any('一' <= c <= '鿿' for c in last):
                        currency = last
                        parts = parts[:-1]

            # Name is everything after the code
            name = ' '.join(parts[1:]) if len(parts) > 1 else code

            if code and maturity_date:
                products.append({
                    'code': code,
                    'name': name.strip(),
                    'currency': currency or '未知',
                    'start_date': start_date,
                    'maturity_date': maturity_date,
                    'duration_months': duration_months,
                    'risk_level': risk_level,
                })

    print(f"Parsed {len(products)} products from catalog")
    return products


def parse_date(date_str):
    """Parse YYYY/MM/DD or YYYY-MM-DD to date object."""
    if not date_str:
        return None
    for fmt in ['%Y/%m/%d', '%Y-%m-%d']:
        try:
            return datetime.strptime(date_str.strip(), fmt).date()
        except ValueError:
            continue
    m = re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})', date_str)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def parse_date_cn(text):
    """Parse Chinese date format: 2026年05月25日."""
    m = re.search(r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', text)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def download_pdf(code, dest_dir):
    """Download a single product PDF. Returns path if successful, None otherwise."""
    url = PDF_URL_TEMPLATE.format(code=code)
    dest_path = dest_dir / f"{code}_PSP_CN.pdf"

    if dest_path.exists():
        print(f"  {code}: already exists, skipped")
        return dest_path

    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
        dest_path.write_bytes(data)
        print(f"  {code}: downloaded ({len(data)} bytes)")
        return dest_path
    except urllib.error.HTTPError as e:
        print(f"  {code}: HTTP {e.code} - skipped")
        return None
    except Exception as e:
        print(f"  {code}: error - {e}")
        return None


def extract_product_data(filepath):
    """Extract metadata from a single product PDF (mirrors extract_products.py logic)."""
    try:
        reader = PyPDF2.PdfReader(str(filepath))
    except Exception:
        return None

    full_text = ''
    for page in reader.pages:
        try:
            t = page.extract_text()
        except Exception:
            t = ''
        if t:
            full_text += t + '\n'

    if not full_text.strip():
        return None

    code = os.path.basename(filepath).replace('_PSP_CN.pdf', '')

    # Extract product name
    name = None
    m = re.search(r'产品名称(?:及产品期次)?[：:]\s*(.+?)(?:。|\n|$)', full_text)
    if m and len(m.group(1).strip()) > 5:
        name = m.group(1).strip().replace('\n', ' ')

    # Extract risk level
    risk = None
    m = re.search(r'产品风险水平[：:]\s*(\d+)\s*[（(]([^）)]+)[）)]', full_text)
    if m:
        risk = {'level': int(m.group(1)), 'desc': m.group(2)}

    # Extract sales period end date
    sales_end = None
    m = re.search(r'销售期[：:]\s*(?:.*?至)?\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', full_text)
    if m:
        sales_end = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    else:
        m = re.search(r'至\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日.*?(?:止|北京时间)', full_text)
        if m:
            sales_end = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    # Extract dates
    start_d, end_d = None, None
    m = re.search(r'起始日[：:]\s*(.+?)(?:\n|$)', full_text)
    if m:
        start_d = parse_date_cn(m.group(1))
    m = re.search(r'到期日[：:]\s*(.+?)(?:\n|$)', full_text)
    if m:
        end_d = parse_date_cn(m.group(1))
        if not end_d:
            dm = re.search(r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', m.group(1))
            if dm:
                end_d = date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))

    # Investment period
    period = None
    m = re.search(r'投资期[：:]\s*(.+?)(?:\n|$)', full_text)
    if m:
        period = m.group(1).strip()

    # Currency
    currency = None
    m = re.search(r'(?:投资(?:及投资回报)?货币|投资货币)[：:]\s*(.+?)(?:\n|$)', full_text)
    if m:
        currency = m.group(1).strip()

    # Min investment
    min_inv = None
    m = re.search(r'最低投资本?金额?[：:]\s*(.+?)(?:\n|$)', full_text)
    if m:
        min_inv = m.group(1).strip()

    # Series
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

    # Determine content (full text, will be cleaned by build_web.py)
    content = full_text.strip()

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
        'content': content,
        'is_available': sales_end and sales_end >= TODAY
    }


def main(catalog_path=None, download=True):
    """Run the full pipeline."""
    catalog = catalog_path or CATALOG_PDF
    if not os.path.exists(str(catalog)):
        print(f"ERROR: Catalog PDF not found: {catalog}")
        return None

    print(f"=" * 60)
    print(f"Full Pipeline - {TODAY}")
    print(f"=" * 60)

    # Step 1: Parse master catalog
    all_products = parse_master_catalog(catalog)

    # Step 2: Filter by maturity date (> today)
    valid = [p for p in all_products
             if p['maturity_date'] and p['maturity_date'] > TODAY]
    expired_maturity = [p for p in all_products
                        if p['maturity_date'] and p['maturity_date'] <= TODAY]
    print(f"\nAfter maturity filter (> {TODAY}): {len(valid)} products")
    print(f"Expired (maturity <= today): {len(expired_maturity)} products")

    # Step 3: Group by currency
    by_currency = {}
    for p in valid:
        curr = p['currency'] or '未知'
        if curr not in by_currency:
            by_currency[curr] = []
        by_currency[curr].append(p)

    print(f"\nProducts by currency:")
    for curr, items in sorted(by_currency.items()):
        print(f"  {curr}: {len(items)} products")

    if not download:
        return {'by_currency': by_currency, 'all': valid, 'expired_maturity': expired_maturity}

    # Step 4: Create currency directories and download PDFs
    print(f"\n--- Downloading PDFs ---")
    downloaded = {}
    download_errors = []

    for currency, items in sorted(by_currency.items()):
        curr_dir = PRODUCTS_DIR / currency
        curr_dir.mkdir(parents=True, exist_ok=True)
        print(f"\n[{currency}] {len(items)} products -> {curr_dir}")

        for i, p in enumerate(items):
            if (i + 1) % 20 == 0:
                print(f"  Progress: {i+1}/{len(items)}")
            result = download_pdf(p['code'], curr_dir)
            if result:
                downloaded[p['code']] = result
            else:
                download_errors.append(p['code'])
            time.sleep(0.3)  # Be polite to the server

    print(f"\nDownloaded: {len(downloaded)} PDFs")
    print(f"Errors: {len(download_errors)}")

    # Step 5: Extract metadata from all downloaded PDFs
    print(f"\n--- Extracting product data ---")
    all_extracted = []
    available = []
    unavailable = []

    for code, filepath in downloaded.items():
        data = extract_product_data(filepath)
        if data:
            all_extracted.append(data)
            if data['is_available']:
                available.append(data)
            else:
                unavailable.append(data)

    print(f"Extracted: {len(all_extracted)} products")
    print(f"Available (sales not ended): {len(available)}")
    print(f"Unavailable (sales ended): {len(unavailable)}")

    # Step 6: Save products_data.json
    output = {
        'generated': TODAY.isoformat(),
        'total': len(all_extracted),
        'available': len(available),
        'unavailable': len(unavailable),
        'products': all_extracted
    }

    with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\nSaved: {OUTPUT_JSON}")
    print(f"File size: {os.path.getsize(OUTPUT_JSON) / (1024*1024):.1f} MB")

    # Step 7: Delete unavailable PDFs
    if unavailable:
        print(f"\nDeleting {len(unavailable)} unavailable product PDFs...")
        deleted = 0
        for p in unavailable:
            for curr_dir_name in by_currency:
                filepath = PRODUCTS_DIR / curr_dir_name / f"{p['code']}_PSP_CN.pdf"
                if filepath.exists():
                    try:
                        os.remove(filepath)
                        deleted += 1
                    except Exception:
                        pass
        print(f"Deleted {deleted} PDFs")

    # Step 8: Run build_web.py
    print(f"\n--- Building web page ---")
    import build_web
    build_web.main()

    return output


if __name__ == '__main__':
    main()
