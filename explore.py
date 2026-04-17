from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context(storage_state="kuaishou_auth.json")
    page = context.new_page()
    page.goto("https://campus.kuaishou.cn/recruit/campus/e/#/campus/my-apply")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(3000)
    
    # 截图
    page.screenshot(path="page_screenshot.png", full_page=True)
    print("截图已保存到 page_screenshot.png")
    
    # 保存页面HTML
    html = page.content()
    with open("page_source.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("页面源码已保存到 page_source.html")
    
    browser.close()
