#!/usr/bin/env python3
"""
Parse HSBC structured product PDF, filter RMB products starting 2026+
with maturity > today, then download product PDFs using the 3-step URL pattern.

PDF instructions (from page 1 of the PDF):
  Step 1: Get product code from product list, e.g. "AG2501A001G"
  Step 2: Replace "AG2501A001G" in the URL with the product code:
    https://www.hsbc.com.cn/investment-platform/internet/aoc-pdf/investments/SRBP/structured/产品编号_PSP_CN.pdf
  Step 3: Open the URL in browser to get the PDF
"""

import PyPDF2
import re
import os
import ssl
import urllib.request
from datetime import date

TODAY = date.today()
URL_TEMPLATE = "https://www.hsbc.com.cn/investment-platform/internet/aoc-pdf/investments/SRBP/structured/{code}_PSP_CN.pdf"

PROJECT_DIR = r"f:\claude-code-project\2026\汇丰中国结构性存款产品项目"
PDF_PATH = os.path.join(PROJECT_DIR, "product.pdf")
DOWNLOAD_DIR = os.path.join(PROJECT_DIR, "products")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


def is_rmb(line):
    """Check if product currency is RMB by looking at the currency field before the first date."""
    # Find the first date
    date_match = re.search(r'(\d{4}/\d{2}/\d{2})', line)
    if not date_match:
        return False

    # Extract text ~15 chars before the first date (where currency is)
    before = line[max(0, date_match.start() - 15):date_match.start()]

    # Check for foreign currencies in the currency field
    if '美元' in before:
        return False
    if '澳元' in before:
        return False
    if '英镑' in before:
        return False
    if '欧元' in before:
        return False
    if '港币' in before:
        return False

    # Also check the entire line for explicit foreign currency mentions as backup
    # (some product names contain currency info)
    # But only in the currency field position, not the product name

    return True


def parse_product_line(line):
    """Parse a product line, return dict or None."""
    m = re.match(r'^([A-Z]{2,}\d{4}[A-Z]\d{3,}[A-Z]?)\s', line)
    if not m:
        return None

    code = m.group(1)

    # Find all dates (YYYY/MM/DD)
    dates = re.findall(r'\d{4}/\d{2}/\d{2}', line)
    if len(dates) < 2:
        return None

    return {
        'code': code,
        'start_date': dates[0],
        'end_date': dates[1],
        'line': line
    }


def parse_all_products():
    """Extract all unique products from the PDF."""
    reader = PyPDF2.PdfReader(PDF_PATH)
    products = []
    seen = set()

    for page_num, page in enumerate(reader.pages):
        text = page.extract_text()
        if not text:
            continue

        for line in text.split('\n'):
            line = line.strip()
            p = parse_product_line(line)
            if not p:
                continue
            if p['code'] in seen:
                continue
            seen.add(p['code'])
            p['page'] = page_num + 1
            products.append(p)

    return products


def filter_products(products):
    """Filter: RMB currency, start date 2026+, maturity date > today."""
    result = []
    for p in products:
        if not is_rmb(p['line']):
            continue

        if not p['start_date'].startswith('2026'):
            continue

        try:
            end_d = date.fromisoformat(p['end_date'].replace('/', '-'))
        except ValueError:
            continue

        if end_d <= TODAY:
            continue

        result.append(p)

    return result


def download_pdf(code):
    """Download a single product PDF. Returns (status, info)."""
    url = URL_TEMPLATE.format(code=code)
    filepath = os.path.join(DOWNLOAD_DIR, f"{code}_PSP_CN.pdf")

    if os.path.exists(filepath):
        return 'skip', 0

    ctx = ssl.create_default_context()

    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
            with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
                data = resp.read()
                with open(filepath, 'wb') as f:
                    f.write(data)
                return 'ok', len(data)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return '404', 0
            if attempt == 2:
                return 'error', e.code
        except Exception as e:
            if attempt == 2:
                return 'error', str(e)

    return 'error', 0


def main():
    print("=" * 60)
    print("HSBC Structured Deposit Product Parser & Downloader")
    print(f"Date: {TODAY}")
    print(f"Criteria: Currency=RMB, Start>=2026, Maturity>{TODAY}")
    print("=" * 60)

    # Step 1: Parse
    print("\n[Step 1] Parsing all products from product.pdf...")
    all_products = parse_all_products()
    print(f"  Total products parsed: {len(all_products)}")

    # Step 2: Filter
    print("\n[Step 2] Filtering (RMB + start>=2026 + maturity>today)...")
    matching = filter_products(all_products)
    matching.sort(key=lambda p: (p['start_date'], p['code']))

    print(f"  Matching products: {len(matching)}")
    print(f"\n  {'Code':<20} {'Start':<12} {'Maturity':<12}")
    print(f"  {'-'*44}")
    for p in matching:
        print(f"  {p['code']:<20} {p['start_date']:<12} {p['end_date']:<12}")

    # Step 3: Download
    print(f"\n[Step 3] Downloading {len(matching)} product PDFs...")
    print(f"  Dir: {DOWNLOAD_DIR}")
    print(f"  URL: {URL_TEMPLATE.format(code='{CODE}')}")
    print()

    ok = skip = not_found = errors = 0
    for i, p in enumerate(matching):
        code = p['code']
        status, info = download_pdf(code)
        if status == 'ok':
            print(f"  [{i+1}/{len(matching)}] OK  {code} ({info} bytes)")
            ok += 1
        elif status == 'skip':
            print(f"  [{i+1}/{len(matching)}] SKIP {code}")
            skip += 1
        elif status == '404':
            print(f"  [{i+1}/{len(matching)}] 404 {code}")
            not_found += 1
        else:
            print(f"  [{i+1}/{len(matching)}] ERR {code}: {info}")
            errors += 1

    print(f"\n{'=' * 60}")
    print(f"Done: {ok} ok, {skip} skipped, {not_found} not-found, {errors} errors")
    print(f"Files: {DOWNLOAD_DIR}")


if __name__ == '__main__':
    main()
