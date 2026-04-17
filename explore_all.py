"""
对已登录的公司进行截图、保存HTML，并自动分析候选CSS选择器。
用法：python3 explore_all.py           （探测所有已登录的公司）
      python3 explore_all.py 字节跳动    （只探测指定公司）
"""
import json
import os
import re
import sys
from collections import Counter
from playwright.sync_api import sync_playwright

# 常见的状态关键字，用于找 status_tag
STATUS_KEYWORDS = [
    "简历投递", "投递成功", "已投递", "简历筛选", "笔试", "面试", "Offer", "offer",
    "录用", "通过", "不合适", "拒绝", "终止", "结束", "进行中", "待处理",
    "审核中", "HR已查看", "等待", "流程"
]

# 候选 record_list 的类名关键字（出现多次才算列表项）
RECORD_CLASS_KEYWORDS = [
    "record", "item", "card", "row", "deliver", "apply", "resume",
    "job", "position", "entry", "post", "application", "list-item"
]

# 候选 job_title 的标签或类名
TITLE_TAGS = ["h1", "h2", "h3", "h4"]
TITLE_CLASS_KEYWORDS = ["title", "name", "job", "position", "post"]

# 候选 step（流程节点）的类名关键字
STEP_CLASS_KEYWORDS = ["step", "stage", "process", "flow", "node", "status-item"]


def try_import_bs4():
    try:
        from bs4 import BeautifulSoup
        return BeautifulSoup
    except ImportError:
        return None


def analyze_html(html_path, company_name):
    """解析已保存的HTML，推荐候选CSS选择器"""
    BeautifulSoup = try_import_bs4()
    if not BeautifulSoup:
        print("  提示：安装 beautifulsoup4 可获得自动选择器分析（pip install beautifulsoup4）")
        return

    with open(html_path, encoding="utf-8") as f:
        soup = BeautifulSoup(f, "html.parser")

    print(f"\n  ┌─── {company_name} 选择器分析 ───")

    # ── 1. 候选 record_list（寻找重复2次以上的"列表项"类名）──
    class_counter = Counter()
    for el in soup.find_all(class_=True):
        for cls in el.get("class", []):
            cls_lower = cls.lower()
            if any(kw in cls_lower for kw in RECORD_CLASS_KEYWORDS):
                class_counter[cls] += 1

    record_candidates = [(cls, cnt) for cls, cnt in class_counter.most_common(8) if cnt >= 2]
    print("  │ 候选 record_list（重复≥2次的列表元素）:")
    if record_candidates:
        for cls, cnt in record_candidates[:5]:
            print(f"  │   .{cls}  ×{cnt}")
    else:
        print("  │   未找到明显重复类名，请手动检查 HTML")

    # ── 2. 候选 job_title ──
    print("  │ 候选 job_title（标题元素）:")
    seen_titles = set()
    for tag in TITLE_TAGS:
        for el in soup.find_all(tag):
            text = el.get_text(strip=True)
            cls = " ".join(el.get("class", []))
            if text and text not in seen_titles and len(text) < 60:
                seen_titles.add(text)
                hint = f".{cls.split()[0]}" if cls else tag
                print(f"  │   {tag} / {hint}: \"{text[:30]}\"")
                if len(seen_titles) >= 4:
                    break
        if len(seen_titles) >= 4:
            break
    # 按类名找
    for el in soup.find_all(class_=True):
        cls_list = el.get("class", [])
        if any(kw in c.lower() for c in cls_list for kw in TITLE_CLASS_KEYWORDS):
            text = el.get_text(strip=True)
            if text and len(text) < 60 and text not in seen_titles:
                seen_titles.add(text)
                print(f"  │   .{cls_list[0]}: \"{text[:30]}\"")
                if len(seen_titles) >= 6:
                    break

    # ── 3. 候选 status_tag（含状态关键字的小文本元素）──
    print("  │ 候选 status_tag（含状态文字的元素）:")
    status_found = []
    for el in soup.find_all(class_=True):
        text = el.get_text(strip=True)
        if any(kw in text for kw in STATUS_KEYWORDS) and 1 < len(text) <= 15:
            cls_list = el.get("class", [])
            selector = f".{cls_list[0]}" if cls_list else el.name
            if selector not in [s for s, _ in status_found]:
                status_found.append((selector, text))
    if status_found:
        for sel, text in status_found[:6]:
            print(f"  │   {sel}: \"{text}\"")
    else:
        print("  │   未找到，请在 HTML 中搜索状态文字所在元素的 class")

    # ── 4. 候选 step_list / step_text / step_done_class ──
    print("  │ 候选 step_list（流程节点）:")
    step_counter = Counter()
    for el in soup.find_all(class_=True):
        for cls in el.get("class", []):
            if any(kw in cls.lower() for kw in STEP_CLASS_KEYWORDS):
                step_counter[cls] += 1
    step_candidates = [(c, n) for c, n in step_counter.most_common(6) if n >= 2]
    if step_candidates:
        for cls, cnt in step_candidates[:4]:
            print(f"  │   .{cls}  ×{cnt}")
        # 尝试找 step_done_class（找带有 active/done/over/finish/current 的变体）
        done_keywords = ["active", "done", "over", "finish", "current", "passed", "complete"]
        done_classes = []
        for el in soup.find_all(class_=True):
            cls_str = " ".join(el.get("class", []))
            if any(kw in cls_str.lower() for kw in done_keywords):
                if any(kw in cls_str.lower() for kw in STEP_CLASS_KEYWORDS):
                    done_classes.append(cls_str.strip())
        if done_classes:
            print(f"  │   step_done_class 候选: {done_classes[0].split()[-1]}")
    else:
        print("  │   未找到明显流程节点，该公司可能无多步骤流程展示")

    print("  └─────────────────────────────────")


with open("config.json", "r", encoding="utf-8") as f:
    config = json.load(f)

target = sys.argv[1] if len(sys.argv) > 1 else None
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

        print(f"\n正在探测：{name}...")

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

            # 分析HTML，推荐选择器
            analyze_html(html_path, name)

        except Exception as e:
            print(f"  {name} 探测失败：{e}")

print("\n全部完成！截图保存在 screenshots/ 文件夹")
print("根据以上选择器建议，将对应值填入 config.json 的 selectors 字段。")
