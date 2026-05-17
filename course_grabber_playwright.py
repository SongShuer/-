"""
上海大学 正方教务系统 选课抢课脚本
目标：苏轼与中国文人画、中国经典音乐、外国经典音乐、意大利文艺复兴时期的艺术与爱
"""
import time
from datetime import datetime
from playwright.sync_api import sync_playwright

LOGIN_URL = "https://jwxt.shu.edu.cn/jwglxt/xtgl/login_slogin.html"
COURSE_PAGE = "https://jwxt.shu.edu.cn/jwglxt/xsxk/zzxkyzb_cxZzxkYzbIndex.html?doType=details&gnmkdm=N253512&layout=default"

TARGETS = ["开天辟地", "大国方略", "创新中国"]
SCHEDULE_TIME = "2026-05-15 11:59:58"


def search_and_scan(page, target):
    """搜索一门课，展开面板，返回有余量的教学班行元素列表"""
    # 输入搜索词
    search_input = page.query_selector("input[name='searchInput']")
    if search_input:
        search_input.click()
        search_input.fill("")
        time.sleep(0.05)
        search_input.fill(target)
        time.sleep(0.05)

    # 点查询
    query_btn = page.query_selector("button[name='query']")
    if query_btn:
        query_btn.click()
        time.sleep(0.8)

    # JS 强制展开所有面板（不触发动画，不等待）
    try:
        page.evaluate("""() => {
            document.querySelectorAll('.panel-heading.kc_head, .panel-heading, .kc_head, [data-toggle="collapse"], [aria-expanded="false"], .accordion-toggle, .collapsed').forEach(el => {
                el.classList.add('in');
                el.classList.remove('collapsed');
                el.setAttribute('aria-expanded', 'true');
                const target = el.getAttribute('data-target') || el.getAttribute('href');
                if (target) {
                    const panel = document.querySelector(target);
                    if (panel) {
                        panel.classList.add('in');
                        panel.classList.remove('collapsed');
                        panel.setAttribute('aria-expanded', 'true');
                        panel.style.display = 'block';
                    }
                }
                const parent = el.closest('.panel');
                if (parent) {
                    const body = parent.querySelector('.panel-collapse, .collapse, .panel-body');
                    if (body) {
                        body.classList.add('in');
                        body.style.display = 'block';
                    }
                }
            });
        }""")
    except:
        pass
    time.sleep(0.1)

    # 找有余量的教学班
    available = []
    rows = page.query_selector_all("tr.body_tr")
    for row in rows:
        try:
            an_el = row.query_selector(".an")
            btn_text = an_el.inner_text().strip() if an_el else ""

            # 跳过禁选和已满的
            if "禁选" in btn_text or "已满" in btn_text:
                continue

            # 有余量：按钮文字不是"禁选"
            jxbmc_el = row.query_selector(".jxbmc a")
            sksj_el = row.query_selector(".sksj")
            rsxx_el = row.query_selector(".rsxx")
            xqumc_el = row.query_selector(".xqumc")

            name = jxbmc_el.inner_text().strip() if jxbmc_el else "?"
            sksj = sksj_el.inner_text().strip() if sksj_el else "?"
            rsxx = rsxx_el.inner_text().strip() if rsxx_el else "?"
            campus = xqumc_el.inner_text().strip() if xqumc_el else ""

            available.append({
                "row": row,
                "name": name,
                "sksj": sksj,
                "rsxx": rsxx,
                "campus": campus,
            })
            print(f"    [{btn_text}] {name} | {sksj} | {campus} | {rsxx}")
        except:
            pass

    return available


def handle_dialogs(page, timeout=5):
    """弹窗处理：读弹窗文字 → 时间冲突点取消(返回True)，其他点确定关闭(返回False)"""
    deadline = time.time() + timeout
    cancelled = False
    while time.time() < deadline:
        # 找可见弹窗
        modal = None
        for sel in [".bootbox", ".modal-dialog", ".modal", ".layui-layer-dialog"]:
            try:
                el = page.query_selector(sel)
                if el and el.is_visible():
                    modal = el
                    break
            except:
                pass

        if not modal:
            break

        # 读弹窗文字
        try:
            msg = modal.inner_text().strip()[:200]
        except:
            msg = ""
        print(f"    [弹窗内容] {msg}")

        # 判断：同时有"确定"和"取消" → 时间冲突 → 点取消跳过
        has_confirm = any(kw in msg for kw in ["确定", "确认", "继续"])
        has_cancel = any(kw in msg for kw in ["取消", "放弃"])
        is_success = any(kw in msg for kw in ["成功", "选课成功", "已选"])

        if has_cancel:
            # 时间冲突弹窗 → 点取消
            for sel in [
                ".bootbox .btn-default", ".bootbox-cancel",
                "button:has-text('取消')", ".modal-dialog .btn-default",
                ".modal .btn-default", "a:has-text('取消')",
            ]:
                try:
                    btn = page.query_selector(sel)
                    if btn and btn.is_visible():
                        btn.click()
                        print(f"    [弹窗] 时间冲突 → 取消")
                        cancelled = True
                        time.sleep(0.3)
                        break
                except:
                    pass
        elif is_success:
            # 选课成功 → 点确定
            for sel in [
                ".bootbox .btn-primary", ".bootbox-accept",
                "button:has-text('确定')", ".modal-dialog .btn-primary",
            ]:
                try:
                    btn = page.query_selector(sel)
                    if btn and btn.is_visible():
                        btn.click()
                        print(f"    [弹窗] 选课成功!")
                        time.sleep(0.2)
                        break
                except:
                    pass
        else:
            # 其他提示（已满/无名额等）→ 点确定关闭
            for sel in [
                ".bootbox .btn-primary", ".bootbox-accept",
                "button:has-text('确定')", "button:has-text('关闭')",
                ".modal-dialog .btn-primary", ".modal .btn-primary",
            ]:
                try:
                    btn = page.query_selector(sel)
                    if btn and btn.is_visible():
                        btn.click()
                        print(f"    [弹窗] 提示 → 关闭")
                        time.sleep(0.2)
                        break
                except:
                    pass

    return cancelled


def main():
    print("=" * 50)
    print("  上海大学 教务系统 选课抢课脚本")
    print(f"  目标: {', '.join(TARGETS)}")
    print(f"  定时: {SCHEDULE_TIME}")
    print("=" * 50)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False, args=["--start-maximized"])
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, locale="zh-CN")

        # 登录
        print("[*] 打开登录页...")
        page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=120_000)
        print("[*] 请登录...")
        page.wait_for_url(lambda u: "login" not in u and "jwglxt" in u, timeout=600_000)
        print("[+] 登录成功\n")

        # 进选课页面
        print("[*] 进入选课页面...")
        page.goto(COURSE_PAGE, wait_until="domcontentloaded", timeout=120_000)
        time.sleep(3)
        page.wait_for_load_state("networkidle", timeout=30_000)
        print("[+] 选课页面加载完成\n")

        print(f"\n{'='*50}")
        print(f"[!] 直接开抢! {datetime.now().strftime('%H:%M:%S')}")
        print(f"{'='*50}\n")

        grabbed = set()
        round_num = 0

        while True:
            round_num += 1
            remaining = [t for t in TARGETS if t not in grabbed]

            now_str = datetime.now().strftime('%H:%M:%S')
            print(f"--- 第 {round_num} 轮 {now_str} [待抢 {len(remaining)}] ---")

            for target in remaining:
                print(f"  搜索: {target}")
                courses = search_and_scan(page, target)

                for c in courses:
                    if target not in c["name"]:
                        continue

                    if "宝山" not in c.get("campus", "") and c.get("campus", ""):
                        print(f"    [跳过] 跨校区: {c['campus']}")
                        continue

                    try:
                        btn = c["row"].query_selector(".an span, .an a, .an button")
                        if not btn:
                            btn = c["row"].query_selector(".an")
                        if not btn:
                            continue

                        btn.click()
                        print(f"    >>> 已点击: {c['name']} | {c['sksj']} | {c['rsxx']}")
                        cancelled = handle_dialogs(page, timeout=5)
                        if cancelled:
                            print(f"    [冲突] 跳过")
                            break
                        grabbed.add(target)
                        print(f"    [+] 已抢: {target}")
                        break
                    except Exception as e:
                        print(f"    [-] 点击失败: {e}")
                        continue

            time.sleep(0.05)


if __name__ == "__main__":
    main()
