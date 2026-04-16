#!/usr/bin/env python3
"""
Scrape ALL medicines from dalilaldwaa.com and save to JSON.
"""

import re
import json
import time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_URL = "https://dalilaldwaa.com"
LIST_URL = BASE_URL + "/medicine-list?page={}"
DETAIL_URL = BASE_URL + "/view-medicine/{}"
TOTAL_PAGES = 2270
OUTPUT_FILE = "/tmp/egypt_medicines_full.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def fetch_list_page(page_num):
    """Fetch a list page and extract medicine IDs and Arabic names."""
    try:
        time.sleep(0.1)
        resp = SESSION.get(LIST_URL.format(page_num), timeout=30)
        resp.raise_for_status()
        html = resp.text
        ids_names = re.findall(r'view-medicine/(\d+)"[^>]*>\s*([^<]+?)\s*</a>', html)
        results = []
        for mid, name in ids_names:
            name = name.strip()
            if name and name != 'عرض التفاصيل':
                results.append((mid, name))
        return page_num, results
    except Exception as e:
        print(f"  [WARN] List page {page_num} failed: {e}")
        return page_num, []


def fetch_detail(med_id, name_ar):
    """Fetch a detail page and extract medicine info."""
    try:
        time.sleep(0.05)
        resp = SESSION.get(DETAIL_URL.format(med_id), timeout=30)
        resp.raise_for_status()
        html = resp.text

        trade_match = re.search(r'الإسم التجاري.*?<[^>]*>\s*([^<]+?)\s*<', html, re.DOTALL)
        generic_match = re.search(r'الإسم العلمي.*?<[^>]*>\s*([^<]+?)\s*<', html, re.DOTALL)
        company_match = re.search(r'الشركات المنتجة.*?view-company/\d+">([^<]+)<', html, re.DOTALL)
        price_match = re.search(r'([\d.]+)\s*جنيها', html)

        trade_name = trade_match.group(1).strip() if trade_match else ""
        generic_name = generic_match.group(1).strip() if generic_match else ""
        company = company_match.group(1).strip().rstrip(',') if company_match else ""
        price = float(price_match.group(1)) if price_match else None

        return {
            "id": med_id,
            "name_ar": name_ar,
            "trade_name": trade_name,
            "generic_name": generic_name,
            "company": company,
            "price": price
        }
    except Exception as e:
        print(f"  [WARN] Detail for medicine {med_id} failed: {e}")
        return {
            "id": med_id,
            "name_ar": name_ar,
            "trade_name": "",
            "generic_name": "",
            "company": "",
            "price": None
        }


def main():
    print("=" * 60)
    print("STEP 1: Scraping list pages to collect medicine IDs")
    print(f"  Total pages to scrape: {TOTAL_PAGES}")
    print("=" * 60)

    all_medicines = {}  # id -> name_ar (dedup)
    completed = 0
    failed_pages = []

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(fetch_list_page, p): p for p in range(1, TOTAL_PAGES + 1)}
        for future in as_completed(futures):
            page_num, results = future.result()
            completed += 1
            for mid, name in results:
                all_medicines[mid] = name
            if not results:
                failed_pages.append(page_num)
            if completed % 100 == 0:
                print(f"  Progress: {completed}/{TOTAL_PAGES} pages done, {len(all_medicines)} unique medicines so far")

    print(f"\n  List scraping complete!")
    print(f"  Total unique medicines found: {len(all_medicines)}")
    print(f"  Pages with no results: {len(failed_pages)}")

    # Retry failed pages once
    if failed_pages:
        print(f"  Retrying {len(failed_pages)} failed pages...")
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(fetch_list_page, p): p for p in failed_pages}
            for future in as_completed(futures):
                page_num, results = future.result()
                for mid, name in results:
                    all_medicines[mid] = name
        print(f"  After retry: {len(all_medicines)} unique medicines")

    print("\n" + "=" * 60)
    print("STEP 2: Scraping detail pages for each medicine")
    print(f"  Total medicines to scrape: {len(all_medicines)}")
    print("=" * 60)

    medicine_list = list(all_medicines.items())  # [(id, name_ar), ...]
    detailed_results = []
    completed = 0

    with ThreadPoolExecutor(max_workers=15) as executor:
        futures = {executor.submit(fetch_detail, mid, name): mid for mid, name in medicine_list}
        for future in as_completed(futures):
            result = future.result()
            detailed_results.append(result)
            completed += 1
            if completed % 500 == 0:
                print(f"  Progress: {completed}/{len(medicine_list)} medicines detailed")

    print(f"\n  Detail scraping complete! Got {len(detailed_results)} records.")

    # Sort by ID for consistent output
    detailed_results.sort(key=lambda x: int(x["id"]))

    print("\n" + "=" * 60)
    print("STEP 3: Saving results")
    print("=" * 60)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(detailed_results, f, ensure_ascii=False, indent=2)

    print(f"  Saved {len(detailed_results)} medicines to {OUTPUT_FILE}")

    # Print some stats
    with_price = sum(1 for m in detailed_results if m["price"] is not None)
    with_company = sum(1 for m in detailed_results if m["company"])
    with_trade = sum(1 for m in detailed_results if m["trade_name"])
    with_generic = sum(1 for m in detailed_results if m["generic_name"])
    print(f"\n  Stats:")
    print(f"    Total medicines: {len(detailed_results)}")
    print(f"    With trade name: {with_trade}")
    print(f"    With generic name: {with_generic}")
    print(f"    With company: {with_company}")
    print(f"    With price: {with_price}")
    print(f"\n  Sample entries:")
    for m in detailed_results[:3]:
        print(f"    {m}")


if __name__ == "__main__":
    main()
