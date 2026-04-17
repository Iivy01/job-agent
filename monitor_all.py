"""
统一监控所有公司的投递状态。
读取 config.json 中已配置选择器的公司，自动巡检。
用法：python3 monitor_all.py
"""
import json
import os
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

CONFIG_FILE = "config.json"
STATE_FILE = "all_state.json"

# 企业微信机器人通知（替换成你自己的key）
WEBHOOK_URL = ""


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


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def check_company(page, company, old_state, new_state):
    """检查单个公司的投递状态"""
    name = company["name"]
    sel = company["selectors"]

    print(f"\n--- {name} ---")

    records = page.query_selector_all(sel["record_list"])

    if not records:
        print(f"  未找到投递记录（可能登录已过期）")
        return

    for record in records:
        # 岗位名称
        title_el = record.query_selector(sel["job_title"])
        title = title_el.inner_text().strip() if title_el else "未知岗位"
        key = f"{name}|{title}"

        # 详细信息
        info_items = record.query_selector_all(sel["info_items"])
        details = [item.inner_text().strip() for item in info_items]

        # 状态标签
        tag_el = record.query_selector(sel["status_tag"])
        tag = tag_el.inner_text().strip() if tag_el else "进行中"

        # 流程步骤
        steps = record.query_selector_all(sel["step_list"])
        step_info = []
        for step in steps:
            text_el = step.query_selector(sel["step_text"])
            text = text_el.inner_text().strip() if text_el else ""
            classes = step.get_attribute("class") or ""
            done = "已过" if sel["step_done_class"] in classes else "未到"
            step_info.append(f"{text}({done})")

        flow = " -> ".join(step_info)
        new_state[key] = {"tag": tag, "flow": flow, "details": details}

        # 比对状态
        old = old_state.get(key, {})
        old_tag = old.get("tag", "")

        if old_tag and old_tag != tag:
            notify(
                f"状态变化！\n"
                f"公司：{name}\n"
                f"岗位：{title}\n"
                f"旧状态：{old_tag}\n"
                f"新状态：{tag}\n"
                f"流程：{flow}"
            )
        elif tag in ["已结束", "不合适", "不匹配", "已拒绝", "已终止"]:
            if not old_tag:
                notify(
                    f"岗位已结束\n"
                    f"公司：{name}\n"
                    f"岗位：{title}\n"
                    f"状态：{tag}\n"
                    f"详情：{'，'.join(details)}\n"
                    f"建议：尽快投递下一个目标岗位"
                )

        print(f"  岗位：{title}")
        print(f"  状态：{tag}")
        print(f"  流程：{flow}")


def main():
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        config = json.load(f)

    old_state = load_state()
    new_state = {}
    checked = 0

    with sync_playwright() as p:
        for company in config["companies"]:
            name = company["name"]
            auth_file = company["auth_file"]

            # 跳过未配置选择器的公司
            if not company.get("selectors"):
                continue

            # 跳过未登录的公司
            if not os.path.exists(auth_file):
                print(f"\n跳过 {name}：未找到 {auth_file}")
                continue

            try:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(storage_state=auth_file)
                page = context.new_page()
                page.goto(company["apply_url"])
                page.wait_for_load_state("networkidle")
                page.wait_for_timeout(3000)

                check_company(page, company, old_state, new_state)
                checked += 1

                browser.close()
            except Exception as e:
                print(f"\n{name} 检查失败：{e}")

    save_state(new_state)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[{now}] 巡检完毕，共检查 {checked} 家公司")


if __name__ == "__main__":
    main()
