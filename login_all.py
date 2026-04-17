"""
逐个登录各公司招聘网站，保存登录状态。
用法：python3 login_all.py           （逐个登录所有公司）
      python3 login_all.py 快手       （只登录指定公司）
"""
import json
import sys
from playwright.sync_api import sync_playwright

with open("config.json", "r", encoding="utf-8") as f:
    config = json.load(f)

# 如果指定了公司名，只登录那一家
target = sys.argv[1] if len(sys.argv) > 1 else None

with sync_playwright() as p:
    for company in config["companies"]:
        name = company["name"]

        if target and target != name:
            continue

        print(f"\n{'='*40}")
        print(f"正在处理：{name}")
        print(f"网址：{company['apply_url']}")
        print(f"{'='*40}")

        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()
        page.goto(company["apply_url"])

        input(f"\n请在浏览器中登录 {name}，看到投递记录后回到终端按回车...")

        context.storage_state(path=company["auth_file"])
        print(f"{name} 登录状态已保存到 {company['auth_file']}")
        browser.close()

print("\n全部完成！")
