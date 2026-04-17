from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context()
    page = context.new_page()
    page.goto("https://campus.kuaishou.cn/recruit/campus/e/#/campus/my-apply")
    input("\n== 请在弹出的浏览器中登录，登录成功看到你的投递列表后，回到终端按回车 ==\n")
    context.storage_state(path="kuaishou_auth.json")
    print("登录状态已保存到 kuaishou_auth.json")
    browser.close()
