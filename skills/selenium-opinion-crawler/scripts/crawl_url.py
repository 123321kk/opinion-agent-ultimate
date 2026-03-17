#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import urllib.request
from dataclasses import asdict, dataclass, field
from html import unescape
from pathlib import Path
from typing import List, Optional


@dataclass(slots=True)
class CrawlResult:
    record_id: str
    source: str
    platform: str
    title: str
    content: str
    url: str
    snippet: str
    author: str = ""
    published_at: str = ""
    evidence_type: str = "crawl_detail"
    engagement: dict = field(default_factory=dict)
    keywords: List[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    vector: List[float] = field(default_factory=list)



def strip_html(html: str) -> str:
    html = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.I)
    html = re.sub(r"<style[\s\S]*?</style>", " ", html, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", html)
    text = unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()



def safe_excerpt(text: str, limit: int = 180) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] + ("..." if len(text) > limit else "")



def guess_platform(url: str, hint: str = "") -> str:
    if hint:
        return hint
    mapping = {
        "xiaohongshu": "小红书",
        "douyin": "抖音",
        "bilibili": "B站",
        "tieba": "贴吧",
        "toutiao": "头条",
        "kuaishou": "快手",
        "weibo": "微博",
        "zhihu": "知乎",
    }
    for key, value in mapping.items():
        if key in url:
            return value
    return "网页"



def requests_fetch(url: str, timeout: int = 20) -> tuple[str, List[str]]:
    errors: List[str] = []
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; OpinionCrawler/0.1)"
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        return html, errors
    except Exception as exc:
        errors.append(f"requests_fetch_failed:{exc}")
        return "", errors



def selenium_fetch(url: str, wait_for_selector: str = "", timeout: int = 20) -> tuple[str, List[str]]:
    errors: List[str] = []
    try:
        from selenium import webdriver  # type: ignore
        from selenium.webdriver.chrome.options import Options  # type: ignore
        from selenium.webdriver.chrome.service import Service  # type: ignore
        from selenium.webdriver.common.by import By  # type: ignore
        from selenium.webdriver.safari.options import Options as SafariOptions  # type: ignore
        from selenium.webdriver.support.ui import WebDriverWait  # type: ignore
    except Exception as exc:
        return "", [f"selenium_import_failed:{exc}"]

    def _wait_and_dump(driver) -> str:
        wait = WebDriverWait(driver, timeout)
        wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
        if wait_for_selector:
            wait.until(lambda d: d.find_element(By.CSS_SELECTOR, wait_for_selector))
        return driver.page_source

    driver = None
    try:
        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--allow-insecure-localhost")
        chrome_binary = os.getenv("CHROME_BINARY") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        if Path(chrome_binary).exists():
            options.binary_location = chrome_binary
        driver_path = os.getenv("CHROMEDRIVER_PATH") or shutil.which("chromedriver")
        if driver_path:
            driver = webdriver.Chrome(service=Service(executable_path=driver_path), options=options)
        else:
            driver = webdriver.Chrome(options=options)
        driver.get(url)
        return _wait_and_dump(driver), errors
    except Exception as exc:
        errors.append(f"chrome_webdriver_failed:{exc}")
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass

    driver = None
    try:
        driver = webdriver.Safari(options=SafariOptions())
        driver.get(url)
        return _wait_and_dump(driver), errors
    except Exception as exc:
        errors.append(f"safari_webdriver_failed:{exc}")
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass

    if not shutil.which("chromedriver"):
        errors.append("webdriver_hint:missing_chromedriver_in_path")
    if not os.getenv("CHROMEDRIVER_PATH"):
        errors.append("webdriver_hint:set_CHROMEDRIVER_PATH_if_driver_is_installed_elsewhere")
    if Path("/Applications/Google Chrome.app").exists():
        errors.append("webdriver_hint:google_chrome_detected_but_driver_unavailable")
    if shutil.which("safaridriver"):
        errors.append("webdriver_hint:enable_Safari_Allow_Remote_Automation_to_use_safaridriver")
    return "", errors



def select_text(html: str, css_target: str = "") -> tuple[str, str, str, str]:
    title = ""
    body = ""
    author = ""
    published_at = ""
    try:
        from bs4 import BeautifulSoup  # type: ignore
    except Exception:
        body = strip_html(html)
        title_match = re.search(r"<title>(.*?)</title>", html, flags=re.I | re.S)
        title = unescape(title_match.group(1).strip()) if title_match else ""
        return title, body, author, published_at

    soup = BeautifulSoup(html, "html.parser")
    if css_target:
        node = soup.select_one(css_target)
        if node:
            body = node.get_text(" ", strip=True)
    if not body:
        node = soup.select_one("article") or soup.select_one("main") or soup.body
        if node:
            body = node.get_text(" ", strip=True)
    title_node = soup.select_one("title") or soup.select_one("h1")
    if title_node:
        title = title_node.get_text(" ", strip=True)
    author_node = soup.select_one("[rel='author']") or soup.select_one(".author")
    if author_node:
        author = author_node.get_text(" ", strip=True)
    time_node = soup.select_one("time")
    if time_node:
        published_at = time_node.get("datetime") or time_node.get_text(" ", strip=True)
    return title, body, author, published_at



def crawl(url: str, platform: str = "", title_hint: str = "", prefer_selenium: bool = False, wait_for_selector: str = "", css_target: str = "") -> CrawlResult:
    errors: List[str] = []
    method = "requests"
    html = ""
    if prefer_selenium:
        html, step_errors = selenium_fetch(url, wait_for_selector=wait_for_selector)
        errors.extend(step_errors)
        if html:
            method = "selenium"
    if not html:
        html, step_errors = requests_fetch(url)
        errors.extend(step_errors)
    if not html:
        raise RuntimeError("failed_to_fetch_url")
    title, body, author, published_at = select_text(html, css_target=css_target)
    title = title or title_hint or "(无标题)"
    body = re.sub(r"\s+", " ", body).strip()
    record_id = "crawl-" + hashlib.md5((url + title).encode("utf-8")).hexdigest()[:16]
    return CrawlResult(
        record_id=record_id,
        source="selenium-crawler",
        platform=guess_platform(url, platform),
        title=title,
        content=body,
        url=url,
        snippet=safe_excerpt(body),
        author=author,
        published_at=published_at,
        metadata={"method": method, "errors": errors},
    )



def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Crawl a single page into normalized JSON.")
    parser.add_argument("--url", required=True)
    parser.add_argument("--platform", default="")
    parser.add_argument("--title-hint", default="")
    parser.add_argument("--prefer-selenium", action="store_true")
    parser.add_argument("--wait-for-selector", default="")
    parser.add_argument("--css-target", default="")
    parser.add_argument("--output", required=True)
    return parser



def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    result = crawl(
        url=args.url,
        platform=args.platform,
        title_hint=args.title_hint,
        prefer_selenium=args.prefer_selenium,
        wait_for_selector=args.wait_for_selector,
        css_target=args.css_target,
    )
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(asdict(result), ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # pragma: no cover - CLI fallback
        print(f"[crawl_url] error: {exc}", file=sys.stderr)
        sys.exit(1)
