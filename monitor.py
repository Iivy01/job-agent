import json
import os
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

# ========== 配置区 ==========
AUTH_FILE = "kuaishou_auth.json"
STATE_FILE = "kuaishou_state.json"
URL = "https://campus.kuaishou.cn/recruit/campus/e/#/campus/my-apply"

# 企业微信机器人通知（替换成你自己的key）
WEBHOOK_URL = ""


# ========== 通知函数 ==========
def notify(msg):
    print(f"[通知] {msg}")
    if WEBHOOK_URL:
        try:
            requests.post(WEBHOOK_URL, json={
                "msgtype": "text",
                "text": {"content": msg}
            })
        except Exception as e:
            print(f"通知发送失败: {e}")


# ========== 加载上次状态 ==========
def load_old_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


# ========== 主逻辑 ==========
def check():
    old_state = load_old_state()
    new_state = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(storage_state=AUTH_FILE)
        page = context.new_page()
        page.goto(URL)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(3000)

        # 找到所有投递记录
        records = page.query_selector_all(".apply-record-container")

        if not records:
            notify("未找到任何投递记录，可能登录已过期，请重新运行 save_login.py")
            browser.close()
            return

        for record in records:
            # 岗位名称
            title_el = record.query_selector("h3")
            title = title_el.inner_text().strip() if title_el else "未知岗位"

            # 详细信息
            info_items = record.query_selector_all(".info-item")
            details = [item.inner_text().strip() for item in info_items]

            # 当前状态标签（已结束/不合适/等）
            tag_el = record.query_selector(".k-campus-process-tag-text")
            tag = tag_el.inner_text().strip() if tag_el else "进行中"

            # 各阶段状态
            steps = record.query_selector_all(".status-item-container")
            step_info = []
            for step in steps:
                text_el = step.query_selector(".status-text")
                text = text_el.inner_text().strip() if text_el else ""
                classes = step.get_attribute("class") or ""
                status = "已过" if "processing-over" in classes else "未到"
                step_info.append(f"{text}({status})")

            flow = " -> ".join(step_info)
            new_state[title] = {"tag": tag, "flow": flow, "details": details}

            # 和上次状态比对
            old = old_state.get(title, {})
            old_tag = old.get("tag", "")

            if old_tag and old_tag != tag:
                notify(
                    f"状态变化！\n"
                    f"岗位：{title}\n"
                    f"旧状态：{old_tag}\n"
                    f"新状态：{tag}\n"
                    f"流程：{flow}"
                )
            elif tag in company.get("end_tags", ["已结束", "不合适", "不匹配", "已拒绝", "已终止", "流程终止"]):
                if not old_tag:
                    notify(
                        f"岗位已结束\n"
                        f"岗位：{title}\n"
                        f"状态：{tag}\n"
                        f"详情：{'，'.join(details)}\n"
                        f"建议：尽快投递下一个目标岗位"
                    )

            print(f"岗位：{title}")
            print(f"  状态：{tag}")
            print(f"  流程：{flow}")
            print(f"  详情：{'，'.join(details)}")
            print()

        save_state(new_state)
        browser.close()

    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{now}] 检查完毕，共 {len(new_state)} 条记录")


if __name__ == "__main__":
    check()