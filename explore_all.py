"""
对已登录的公司进行截图和保存HTML，用于分析页面结构。
用法：python3 explore_all.py           （探测所有已登录的公司）
      python3 explore_all.py 字节跳动    （只探测指定公司）
"""
import json
import os
import sys
from playwright.sync_api import sync_playwright

with open("config.json", "r", encoding="utf-8") as f:
    config = json.load(f)

target = sys.argv[1] if len(sys.argv) > 1 else None

# 创建截图目录
os.makedirs("screenshots", exist_ok=True)

with sync_playwright() as p:
    for company in config["companies"]:
        name = company["name"]
        auth_file = company["auth_file"]

        if target and target != name:
            continue

        if not os.path.exists(auth_file):
            print(f"跳过 {name}：未找到登录文件 {auth_file}，请先运行 login_all.py {name}")
            continue

        print(f"正在探测：{name}...")

        try:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(storage_state=auth_file)
            page = context.new_page()
            page.goto(company["apply_url"])
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(3000)

            # 截图
            screenshot_path = f"screenshots/{name}.png"
            page.screenshot(path=screenshot_path, full_page=True)
            print(f"  截图已保存：{screenshot_path}")

            # 保存HTML
            html_path = f"screenshots/{name}.html"
            html = page.content()
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(html)
            print(f"  HTML已保存：{html_path}")

            browser.close()
        except Exception as e:
            print(f"  {name} 探测失败：{e}")

print("\n全部完成！截图保存在 screenshots/ 文件夹中")
