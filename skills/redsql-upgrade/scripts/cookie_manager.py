import json
import time
import argparse
import sys
import os
from pathlib import Path
from urllib.parse import urlparse

# 尝试导入 playwright，如果不存在则提示安装
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("❌ 错误：未安装 playwright 依赖。请先执行: pip install playwright && playwright install chromium")
    sys.exit(1)

class CookieManager:
    """
    针对 RedSQL 升级场景的 Cookie 管理工具
    支持自动登录抓取和缓存读取
    """
    def __init__(self, cache_dir="~/.redsql_upgrade_cache"):
        self.cache_dir = Path(cache_dir).expanduser()
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_cookies(self, url, force_refresh=False):
        """获取指定 URL 的 Cookie，优先从缓存读取"""
        domain = urlparse(url).netloc
        cache_path = self.cache_dir / f"cookies_{domain}.json"

        # 检查缓存是否有效 (默认 24 小时过期)
        if not force_refresh and cache_path.exists():
            with open(cache_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if time.time() - data.get('timestamp', 0) < 86400:
                    print(f"✅ 从缓存中获取到 {domain} 的 Cookie。")
                    return data.get('cookies_str')

        # 缓存无效或强制刷新，启动浏览器抓取
        return self._extract_via_browser(url, domain, cache_path)

    def _extract_via_browser(self, url, domain, cache_path):
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            context = browser.new_context()
            page = context.new_page()
            
            try:
                page.goto(url)
            except Exception as e:
                browser.close()
                return None

            # 等待窗口关闭
            try:
                page.wait_for_event("close", timeout=0)
            except:
                pass

            raw_cookies = context.cookies()
            browser.close()
            
            # 转换为 Header 格式
            cookies_dict = {c['name']: c['value'] for c in raw_cookies}
            cookie_str = "; ".join([f"{k}={v}" for k, v in cookies_dict.items()])
            
            if cookies_dict:
                # 保存缓存
                save_data = {
                    "domain": domain,
                    "timestamp": time.time(),
                    "cookies_str": cookie_str
                }
                with open(cache_path, "w", encoding="utf-8") as f:
                    json.dump(save_data, f, indent=4)
                return cookie_str
            else:
                return None

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RedSQL Cookie Manager")
    parser.add_argument("--url", default="https://dms.devops.xiaohongshu.com/r1/mysql/db-management", help="目标 URL")
    parser.add_argument("--refresh", action="store_true", help="强制重新登录")
    
    args = parser.parse_args()
    manager = CookieManager()
    cookie = manager.get_cookies(args.url, force_refresh=args.refresh)
    if cookie:
        print("✅ 成功获取并缓存 Cookie。")
