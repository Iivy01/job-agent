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


def selectors_ready(sel):
    """检查必要选择器是否已配置（record_list、job_title、status_tag 不能为 null）"""
    if not sel:
        return False
    required = ["record_list", "job_title", "status_tag"]
    return all(sel.get(k) for k in required)


def check_company(page, company, old_state, new_state):
    """检查单个公司的投递状态"""
    name = company["name"]
    sel = company["selectors"]
    end_tags = company.get("end_tags", ["已结束", "不合适", "已拒绝", "流程终止"])

    print(f"\n--- {name} ---")

    records = page.query_selector_all(sel["record_list"])

    if not records:
        print(f"  未找到投递记录（可能登录已过期，或 record_list 选择器有误）")
        return

    for record in records:
        # 岗位名称
        title_el = record.query_selector(sel["job_title"])
        title = title_el.inner_text().strip() if title_el else "未知岗位"
        key = f"{name}|{title}"

        # 详细信息（可选）
        details = []
        if sel.get("info_items"):
            info_els = record.query_selector_all(sel["info_items"])
            details = [el.inner_text().strip() for el in info_els]

        # 状态标签
        tag_el = record.query_selector(sel["status_tag"])
        tag = tag_el.inner_text().strip() if tag_el else "进行中"

        # 流程步骤（可选）
        flow = ""
        if sel.get("step_list") and sel.get("step_text"):
            steps = record.query_selector_all(sel["step_list"])
            step_info = []
            for step in steps:
                text_el = step.query_selector(sel["step_text"])
                text = text_el.inner_text().strip() if text_el else ""
                if text:
                    classes = step.get_attribute("class") or ""
                    done_class = sel.get("step_done_class", "")
                    done = "已过" if (done_class and done_class in classes) else "未到"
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
                + (f"流程：{flow}" if flow else "")
            )
        elif not old_tag and tag in end_tags:
            notify(
                f"岗位已结束\n"
                f"公司：{name}\n"
                f"岗位：{title}\n"
                f"状态：{tag}\n"
                + (f"详情：{'，'.join(details)}\n" if details else "")
                + "建议：尽快投递下一个目标岗位"
            )

        print(f"  岗位：{title}")
        print(f"  状态：{tag}")
        if flow:
            print(f"  流程：{flow}")


def main():
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        config = json.load(f)

    old_state = load_state()
    new_state = {}
    checked = 0
    skipped = []

    with sync_playwright() as p:
        for company in config["companies"]:
            name = company["name"]
            auth_file = company["auth_file"]
            sel = company.get("selectors")

            # 跳过未配置必要选择器的公司
            if not selectors_ready(sel):
                skipped.append(name)
                continue

            # 跳过未登录的公司
            if not os.path.exists(auth_file):
                print(f"\n跳过 {name}：未找到 {auth_file}，请先运行 login_all.py {name}")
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
    if skipped:
        print(f"跳过（选择器未配置）：{', '.join(skipped)}")
        print("运行 python3 explore_all.py <公司名> 可获取选择器建议")


if __name__ == "__main__":
    main()
