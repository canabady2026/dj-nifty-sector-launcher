#!/usr/bin/env python3
"""DJ Nifty sector launcher: one Chromium window per sector, tabs within it.

Uses desktop keyboard shortcuts for window/tab placement, then Playwright CDP
for Dhan chart navigation and exact NSE instrument selection. Chart-only.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from typing import Dict, List, Tuple

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

CDP_URL_DEFAULT = "http://127.0.0.1:9223"
CHART_URL = "https://charts.dhan.co/"
MANAGED_PREFIX = "DJ_NIFTY_SECTOR::"

SECTORS: Dict[str, List[Tuple[str, str]]] = {
    "NIFTY Services Sector": [("Bharti Airtel", "BHARTIARTL")],
    "NIFTY Infra": [("Adani Enterprises", "ADANIENT"), ("Adani Ports & SEZ", "ADANIPORTS"), ("Larsen & Toubro", "LT"), ("UltraTech Cement", "ULTRACEMCO"), ("Grasim Industries", "GRASIM"), ("Bharat Electronics", "BEL"), ("LMW", "LMW")],
    "NIFTY Energy": [("Power Grid Corporation of India", "POWERGRID"), ("Oil & Natural Gas Corporation", "ONGC"), ("Reliance Industries", "RELIANCE"), ("Coal India", "COALINDIA"), ("NTPC", "NTPC")],
    "NIFTY Metal": [("Hindalco Industries", "HINDALCO"), ("JSW Steel", "JSWSTEEL"), ("Tata Steel", "TATASTEEL")],
    "NIFTY IT": [("HCL Technologies", "HCLTECH"), ("Infosys", "INFY"), ("Tata Consultancy Services", "TCS"), ("Tech Mahindra", "TECHM"), ("Wipro", "WIPRO")],
    "NIFTY Pharma": [("Sun Pharmaceutical", "SUNPHARMA"), ("Dr Reddys Laboratories", "DRREDDY"), ("Apollo Hospitals", "APOLLOHOSP"), ("Cipla", "CIPLA")],
    "NIFTY Consumption": [("Trent", "TRENT"), ("Eternal", "ETERNAL"), ("Asian Paints", "ASIANPAINT"), ("Titan", "TITAN")],
    "NIFTY FMCG": [("ITC", "ITC"), ("Tata Consumer Products", "TATACONSUM"), ("Nestle", "NESTLEIND")],
    "NIFTY Auto": [("Hero Motocorp", "HEROMOTOCO"), ("Maruti Suzuki", "MARUTI"), ("Bajaj Auto", "BAJAJ-AUTO"), ("Tata Motors Passenger Vehicles", "TMPV"), ("Eicher Motors", "EICHERMOT")],
    "FINNIFTY constituents": [("SBI Life Insurance", "SBILIFE"), ("Shriram Finance", "SHRIRAMFIN"), ("HDFC Life Insurance", "HDFCLIFE"), ("Bajaj Finserv", "BAJAJFINSV"), ("Bajaj Finance", "BAJFINANCE"), ("Jio Financial Services", "JIOFIN")],
    "NIFTY PSU Bank": [("State Bank of India", "SBIN")],
    "NIFTY Private Bank": [("Indusind Bank", "INDUSINDBK"), ("HDFC Bank", "HDFCBANK"), ("Axis Bank", "AXISBANK"), ("ICICI Bank", "ICICIBANK"), ("Kotak Bank", "KOTAKBANK")],
}


def print_sector_menu() -> None:
    print("\nAvailable sectors:")
    for number, (name, stocks) in enumerate(SECTORS.items(), start=1):
        print(f"  {number}. {name} ({len(stocks)} stocks)")


def parse_sector_selection(raw: str):
    """Parse comma-separated numbers and inclusive ranges, e.g. 2, 4-7, 9."""
    selected_numbers = set()
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if not parts:
        raise ValueError("No sectors selected.")

    for part in parts:
        if "-" in part:
            match = re.fullmatch(r"\s*(\d+)\s*-\s*(\d+)\s*", part)
            if not match:
                raise ValueError(f"Invalid range: {part!r}")
            start, end = map(int, match.groups())
            if start > end:
                raise ValueError(f"Range must be ascending: {part!r}")
            selected_numbers.update(range(start, end + 1))
        else:
            if not part.isdigit():
                raise ValueError(f"Invalid sector number: {part!r}")
            selected_numbers.add(int(part))

    max_number = len(SECTORS)
    invalid = sorted(n for n in selected_numbers if n < 1 or n > max_number)
    if invalid:
        raise ValueError(
            f"Invalid sector number(s): {', '.join(map(str, invalid))}. "
            f"Choose 1-{max_number}."
        )

    return [
        (number - 1, name, stocks)
        for number, (name, stocks) in enumerate(SECTORS.items(), start=1)
        if number in selected_numbers
    ]


def get_selected_sectors(raw_selection=None):
    print_sector_menu()
    while True:
        raw = raw_selection
        if raw is None:
            raw = input("\nEnter sectors to open (e.g. 2, 4-7, 9; or 'all'): ").strip()
        if raw.lower() == "all":
            return [
                (index, name, stocks)
                for index, (name, stocks) in enumerate(SECTORS.items())
            ]
        try:
            selected = parse_sector_selection(raw)
            print("\nSelected sectors:")
            for _, name, stocks in selected:
                print(f"  - {name}: {len(stocks)} stocks")
            print(
                f"Total: {len(selected)} sector windows, "
                f"{sum(len(stocks) for _, _, stocks in selected)} stock tabs"
            )
            return selected
        except ValueError as exc:
            print(f"Selection error: {exc}")
            if raw_selection is not None:
                raise
            raw = None


def run_cmd(args: List[str], timeout: int = 8) -> str:
    p = subprocess.run(args, check=True, timeout=timeout, text=True, capture_output=True)
    return p.stdout.strip()


def wm_windows() -> Dict[str, str]:
    """Return {X11 window id: title}."""
    out = run_cmd(["wmctrl", "-l"])
    found: Dict[str, str] = {}
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4:
            found[parts[0]] = parts[3]
    return found


def focus_window(window_id: str) -> None:
    run_cmd(["wmctrl", "-ia", window_id])
    time.sleep(0.25)


def type_marker_in_current_tab(marker_url: str) -> None:
    run_cmd(["xdotool", "key", "--clearmodifiers", "ctrl+l"])
    # A small inter-key delay prevents long marker strings being truncated
    # by the desktop input path on slower systems.
    run_cmd(["xdotool", "type", "--clearmodifiers", "--delay", "12", marker_url])
    run_cmd(["xdotool", "key", "--clearmodifiers", "Return"])
    time.sleep(1.0)


def create_window(anchor_window_id: str, marker_url: str) -> str:
    before = set(wm_windows())
    focus_window(anchor_window_id)
    run_cmd(["xdotool", "key", "--clearmodifiers", "ctrl+n"])
    deadline = time.monotonic() + 15
    new_id = None
    while time.monotonic() < deadline:
        added = [wid for wid in wm_windows() if wid not in before]
        if added:
            new_id = added[-1]
            break
        time.sleep(0.2)
    if not new_id:
        raise RuntimeError("Chromium did not create a new desktop window (Ctrl+N).")
    focus_window(new_id)
    type_marker_in_current_tab(marker_url)
    return new_id


def create_tab(window_id: str, marker_url: str) -> None:
    focus_window(window_id)
    run_cmd(["xdotool", "key", "--clearmodifiers", "ctrl+t"])
    time.sleep(0.2)
    type_marker_in_current_tab(marker_url)


def connect_context(playwright, cdp_url):
    browser = playwright.chromium.connect_over_cdp(cdp_url)
    if not browser.contexts:
        raise RuntimeError("No Chromium browser context is available.")
    return browser, browser.contexts[0]


def set_marker(page, sector: str) -> None:
    page.evaluate("marker => { window.name = marker; }", MANAGED_PREFIX + sector)


def get_marked_sector(page):
    try:
        value = page.evaluate("() => window.name")
        if isinstance(value, str) and value.startswith(MANAGED_PREFIX):
            return value[len(MANAGED_PREFIX):]
    except Exception:
        pass
    return None


def wait_for_dhan(page, timeout_ms: int = 60000) -> None:
    if page.url != CHART_URL:
        page.goto(CHART_URL, wait_until="domcontentloaded", timeout=timeout_ms)
    page.wait_for_timeout(1800)
    page.locator("body").wait_for(state="visible", timeout=timeout_ms)


def select_nse_stock(page, company: str, symbol: str) -> str:
    last_error = None
    for attempt in range(2):
        try:
            page.keyboard.press("Escape")
            page.keyboard.press("a")
            search = page.locator("input.sss-input")
            search.wait_for(state="visible", timeout=15000)
            search.fill(symbol)
            rows = page.locator(".sss-row")
            deadline = time.monotonic() + 20
            matched = None
            while time.monotonic() < deadline:
                for i in range(rows.count()):
                    row = rows.nth(i)
                    try:
                        ticker = row.locator(".sss-row__ticker").inner_text(timeout=900).strip()
                        exchange = row.locator(".sss-row__tags").inner_text(timeout=900).strip()
                        if ticker.upper() == symbol.upper() and exchange.upper() == "NSE":
                            matched = row
                            break
                    except PlaywrightTimeoutError:
                        continue
                if matched:
                    break
                page.wait_for_timeout(350)
            if matched is None:
                raise RuntimeError(f"Exact NSE result not found: {symbol}")
            matched.click()
            page.keyboard.press("Enter")
            page.wait_for_function(
                "s => document.title.toUpperCase().startsWith(s.toUpperCase())",
                arg=symbol, timeout=20000,
            )
            page.wait_for_timeout(700)
            return page.title()
        except Exception as exc:
            last_error = exc
            if attempt == 0 and not page.is_closed():
                try:
                    page.keyboard.press("Escape")
                    page.reload(wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(1800)
                except Exception:
                    pass
    raise RuntimeError(str(last_error))


def main() -> int:
    parser = argparse.ArgumentParser(description="Open 49 NSE stocks in 12 separate Dhan sector windows")
    parser.add_argument("--cdp-url", default=CDP_URL_DEFAULT)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--sectors",
        help="Sector numbers/ranges, e.g. '2,4-7,9'. If omitted, prompt interactively."
    )
    args = parser.parse_args()

    total_all = sum(len(v) for v in SECTORS.values())
    if len(SECTORS) != 12 or total_all != 49:
        raise RuntimeError(f"Invalid configuration: {len(SECTORS)} sectors / {total_all} stocks")

    selected_sectors = get_selected_sectors(args.sectors)
    selected_total = sum(len(stocks) for _, _, stocks in selected_sectors)

    if args.dry_run:
        print("\nDry run — no browser changes.")
        for original_index, name, stocks in selected_sectors:
            print(f"\n{name} ({len(stocks)}): " + ", ".join(s for _, s in stocks))
        print(f"\nConfiguration: {len(selected_sectors)} sector windows, {selected_total} stock tabs")
        return 0

    with sync_playwright() as p:
        try:
            browser, context = connect_context(p, args.cdp_url)
        except Exception as exc:
            print(f"Cannot connect to Chromium at {args.cdp_url}: {exc}", file=sys.stderr)
            return 2

        # Use the existing Dhan window for the first selected sector, regardless
        # of its name. This allows any subset (including one that excludes IT).
        dhan_pages = [pg for pg in context.pages if "charts.dhan.co" in pg.url]
        if not dhan_pages:
            print("Open Dhan Charts in the dedicated profile and log in first.", file=sys.stderr)
            return 2
        anchor = dhan_pages[0]
        anchor.bring_to_front()
        anchor_window_id = None
        title = anchor.title()
        for wid, wtitle in wm_windows().items():
            if title and title in wtitle:
                anchor_window_id = wid
                break
        if not anchor_window_id:
            print(f"Could not map the Dhan anchor page to a desktop window: {title}", file=sys.stderr)
            return 2

        # Close only old launcher-managed tabs; preserve unrelated tabs.
        for pg in list(context.pages):
            if pg is not anchor and get_marked_sector(pg):
                try:
                    pg.close()
                except Exception:
                    pass
        try:
            anchor.evaluate("() => { window.name = ''; }")
        except Exception:
            pass

        # Create a uniquely addressable blank target for each selected stock.
        # The first selected sector reuses the existing Dhan window.
        marker_to_stock = {}
        first_index, first_sector, first_stocks = selected_sectors[0]
        sector_windows = {first_sector: anchor_window_id}
        anchor_marker = f"about:blank#DJ_STOCK_{first_index}_0"
        anchor.goto(anchor_marker)
        marker_to_stock[anchor_marker] = (first_sector, 0)

        try:
            for sector_index, sector, stocks in selected_sectors:
                if sector == first_sector:
                    window_id = anchor_window_id
                else:
                    seed_marker = f"about:blank#DJ_STOCK_{sector_index}_0"
                    window_id = create_window(anchor_window_id, seed_marker)
                    sector_windows[sector] = window_id
                    marker_to_stock[seed_marker] = (sector, 0)

                # Add remaining stocks as tabs inside this exact desktop window.
                for stock_index in range(1, len(stocks)):
                    marker = f"about:blank#DJ_STOCK_{sector_index}_{stock_index}"
                    create_tab(window_id, marker)
                    marker_to_stock[marker] = (sector, stock_index)

            # All tab/window targets now exist. Reconnect once so Playwright
            # gets a fresh, complete view of the CDP target list.
            browser.close()
            browser, context = connect_context(p, args.cdp_url)
            print(f"Prepared {len(sector_windows)} selected sector windows and {len(marker_to_stock)} stock tabs.")

            # Chromium canonicalizes the fragment typed through the omnibox
            # to lowercase (for example DJ_STOCK becomes dj_stock). Match
            # marker URLs case-insensitively so the freshly-created targets
            # are found after the CDP reconnect.
            expected_markers = {marker.lower() for marker in marker_to_stock}
            pages_by_marker = {}

            # New tabs can appear in the desktop before their CDP targets are
            # fully published. Poll for all expected markers before declaring
            # any stock target missing.
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                pages_by_marker = {}
                for page in context.pages:
                    normalized_url = page.url.strip().lower()
                    if normalized_url.startswith("about:blank#dj_stock_"):
                        pages_by_marker[normalized_url] = page

                missing_markers = expected_markers - set(pages_by_marker)
                if not missing_markers:
                    break
                time.sleep(0.4)

            if missing_markers:
                print(
                    f"Warning: {len(missing_markers)} stock tab target(s) "
                    "were not visible after waiting 15 seconds."
                )
                for missing in sorted(missing_markers):
                    print(f"  Missing target: {missing}")

            results = []
            for marker, (sector, stock_index) in marker_to_stock.items():
                company, symbol = SECTORS[sector][stock_index]
                page = pages_by_marker.get(marker.lower())
                if page is None:
                    print(f"FAILED: {symbol} — target not found after CDP reconnect ({marker})")
                    results.append((symbol, "TARGET MISSING"))
                    continue
                print(f"\n=== {sector} | {symbol} ===")
                try:
                    page.goto(CHART_URL, wait_until="domcontentloaded", timeout=60000)
                    wait_for_dhan(page)
                    set_marker(page, sector)
                    page.bring_to_front()
                    print(f"Selecting {company} ({symbol})")
                    title = select_nse_stock(page, company, symbol)
                    print(f"VERIFIED: {title}")
                    results.append((symbol, "VERIFIED"))
                except Exception as exc:
                    print(f"FAILED: {symbol} — {exc}")
                    results.append((symbol, "FAILED"))
                # Let Dhan settle before loading the next chart; reduce burst load.
                try:
                    if not page.is_closed():
                        page.wait_for_timeout(900)
                except Exception:
                    pass

            print("\n" + "=" * 54)
            print("DJ NIFTY SECTOR LAUNCHER SUMMARY")
            print("=" * 54)
            verified = sum(1 for _, status in results if status == "VERIFIED")
            for item, status in results:
                print(f"{status:18} {item}")
            print(f"\nVerified: {verified}/{selected_total}")
            print("One Chromium window per sector; stock tabs grouped within each window.")
            print("Browser remains open. No orders were submitted.")
            return 0 if verified == selected_total else 1
        except Exception as exc:
            print(f"LAUNCHER ERROR: {exc}", file=sys.stderr)
            return 2


if __name__ == "__main__":
    raise SystemExit(main())
