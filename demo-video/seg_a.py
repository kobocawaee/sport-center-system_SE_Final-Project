"""段落 0＋流程 A 錄影。前提：reset.sh 剛跑完（時鐘 11/05 10:00）。"""
import re
import sys
import traceback
from playwright.sync_api import sync_playwright
from rec import Actor, Recorder, Panel, launch, clock_set, tick

OUT = "rec_a"
PDF = r"D:\Grad_Study\中央碩一課程\4_軟體工程\軟體工程期末分組作品\sports-center\backend\tests\e2e\fixtures\sample-certificate.pdf"


def R(page, role, name, exact=False):
    return page.get_by_role(role, name=name, exact=exact)


def run(b, rec):
    clock_set("2026-11-05T10:00:00+08:00")
    guest = Actor(b, rec, "訪客")
    g = guest.page

    # ---------- 0-1 首頁 ----------
    guest.show()
    guest.goto("/", wait=1200)
    rec.mark("0-1")
    guest.pause(1500)
    for _ in range(6):
        g.mouse.wheel(0, 160)
        guest.pause(450)
    guest.pause(800)
    g.mouse.wheel(0, -2000)
    guest.pause(1000)
    rec.mark("0-1e")

    # ---------- 0-2 時間控制面板 ----------
    rec.mark("0-2")
    guest.click(R(g, "button", "展開時間控制（開發用）"))
    guest.pause(500)
    guest.highlight(g.get_by_role("region", name="時間控制（開發用）"), 3500)
    guest.clear_hl()
    rec.mark("0-2e")
    g.keyboard.press("Escape")
    guest.pause(300)

    # ---------- A-1 註冊（不放進影片） ----------
    rec.mark("A1")
    guest.goto("/register", wait=500)
    guest.fill(R(g, "textbox", "姓名"), "王淑芬")
    guest.fill(R(g, "textbox", "生日"), "1957-03-15")
    guest.fill(R(g, "textbox", "電話"), "0912345678")
    guest.fill(R(g, "textbox", "Email"), "shufen@example.com")
    guest.fill(R(g, "textbox", "密碼"), "Abc12345")
    guest.click(R(g, "button", "註冊"), after=1500)
    rec.mark("A1e")
    guest.close()

    sf = Actor(b, rec, "會員 淑芬")
    sf.login_member("shufen@example.com", "Abc12345")
    p = sf.page

    # ---------- 1-1 一般價 200 → 申請長者 ----------
    sf.show()
    sf.goto("/m/venues", wait=800)
    rec.mark("1-1")
    sf.click(R(p, "button", re.compile(r"^11\/06")))
    sf.pause(600)
    cell = R(p, "gridcell", re.compile(r"^羽球場A，11\/06 18:00"))
    sf.move_to(cell)
    sf.highlight(cell, 2200)
    sf.clear_hl()
    rec.mark("1-1b")
    sf.click(R(p, "button", re.compile(r"^王淑芬")))  # 會員選單
    sf.pause(300)
    if p.get_by_role("link", name="個人頁").count():
        sf.click(R(p, "link", "個人頁"))
    else:
        sf.goto("/m/profile")
    sf.pause(800)
    member_no = p.get_by_role("region", name="會員 QR 卡").locator("p").first.inner_text().strip()
    print("SHUFEN", member_no)
    reg = p.get_by_role("region", name="身分別與申請")
    reg.scroll_into_view_if_needed()
    sf.pause(500)
    sf.move_to(R(p, "combobox", "申請身分別"))
    p.get_by_role("combobox", name="申請身分別").select_option(label="長者")
    sf.pause(600)
    p.get_by_label("證明文件").set_input_files(PDF) if p.locator("input[type=file]").count() == 0 else p.locator("input[type=file]").set_input_files(PDF)
    sf.move_to(R(p, "button", "證明文件"))
    sf.pause(700)
    sf.click(R(p, "button", "送出申請"), after=1200)
    sf.highlight(reg, 2500)
    sf.clear_hl()
    rec.mark("1-1e")

    # ---------- 1-2 櫃台核准 ----------
    fd = Actor(b, rec, "櫃台人員")
    fd.login_staff("demo_front_desk", "Demo1234")
    q = fd.page
    fd.show()
    fd.goto("/s/category-review", wait=800)
    rec.mark("1-2")
    prev = R(q, "button", re.compile(r"預覽證明文件.*王淑芬"))
    if prev.count():
        fd.click(prev, after=2500)
    fd.click(R(q, "button", "通過").first if R(q, "button", "通過", exact=True).count() else R(q, "button", re.compile("通過")), after=800)
    fd.click(R(q, "button", "確認通過"), after=1800)
    rec.mark("1-2e")

    # ---------- 1-3 核准後 100、預約 ----------
    sf.show()
    sf.goto("/m/venues", wait=600)
    rec.mark("1-3")
    sf.click(R(p, "button", re.compile(r"^11\/06")))
    sf.pause(600)
    cell = R(p, "gridcell", re.compile(r"^羽球場A，11\/06 18:00"))
    sf.move_to(cell)
    sf.highlight(cell, 2000)
    sf.clear_hl()
    sf.click(cell, after=900)
    sf.highlight(p.get_by_role("complementary", name="預約摘要"), 1800)
    sf.clear_hl()
    sf.click(R(p, "button", "確認預約"), after=1200)
    # 可能有確認對話
    dlg = p.get_by_role("dialog")
    if dlg.count() and dlg.get_by_role("button", name=re.compile("確認")).count():
        sf.pause(1500)
        sf.click(dlg.get_by_role("button", name=re.compile("確認")).last, after=1500)
    sf.pause(1500)
    rec.mark("1-3e")

    # ---------- 1-4 付款失敗 / 成功 ----------
    rec.mark("1-4")
    sf.click(R(p, "link", "立即付款"), after=1200)
    sf.click(R(p, "button", "付款失敗"), after=1000)
    sf.highlight(p.get_by_role("alert").first, 2200)
    sf.clear_hl()
    sf.click(R(p, "button", "付款成功"), after=2500)
    rec.mark("1-4b")
    sf.goto("/m/records", wait=1200)
    sf.highlight(p.get_by_text("已確認", exact=True).first, 2500)
    sf.clear_hl()
    rec.mark("1-4e")

    # ---------- 1-5 另一位會員逾時未繳 ----------
    dm = Actor(b, rec, "會員 示範會員")
    dm.login_member("demo.member@example.com", "Demo1234")
    d = dm.page
    dm.show()
    dm.goto("/m/venues", wait=600)
    rec.mark("1-5")
    dm.click(R(d, "button", re.compile(r"^11\/06")))
    dm.click(R(d, "gridcell", re.compile(r"^羽球場A，11\/06 19:00")))
    dm.click(R(d, "button", "確認預約"), after=1000)
    dlg = d.get_by_role("dialog")
    if dlg.count() and dlg.get_by_role("button", name=re.compile("確認")).count():
        dm.click(dlg.get_by_role("button", name=re.compile("確認")).last, after=1200)
    dm.pause(1500)
    rec.mark("1-5b")
    panel = Panel(b, rec)
    panel.show()
    rec.mark("1-5c")
    panel.advance(1500)
    panel.tick()
    rec.mark("1-5d")
    dm.relogin()
    dm.show()
    dm.goto("/m/records", wait=1200)
    dm.highlight(p.get_by_text("逾時未繳費").first if False else d.get_by_text(re.compile("逾時未繳費")).first, 2500)
    dm.clear_hl()
    rec.mark("1-5e")

    # ---------- 1-6 點交 ----------
    panel.show()
    rec.mark("1-6a")
    panel.set("2026-11-06T17:50")
    rec.mark("1-6ae")
    fd.relogin()
    fd.show()
    fd.goto("/s/checkin", wait=800)
    rec.mark("1-6")
    fd.type(R(q, "textbox", "會員編號"), member_no)
    fd.click(R(q, "button", "查詢"), after=1500)
    fd.highlight(q.get_by_role("listitem").filter(has_text="可點交時間").first, 1800); fd.clear_hl()
    fd.click(R(q, "button", re.compile(r"^點交：")), after=1000)
    dlg = q.get_by_role("dialog")
    if dlg.count():
        fd.click(dlg.get_by_role("button", name=re.compile("點交|確認")).last, after=1200)
    fd.pause(1800)
    rec.mark("1-6b")
    sf.relogin()
    sf.show()
    sf.goto("/m/records", wait=1200)
    sf.highlight(p.get_by_text("使用中", exact=True).first, 2500)
    sf.clear_hl()
    rec.mark("1-6e")
    with open(f"{OUT}/member_no.txt", "w") as f:
        f.write(member_no)


if __name__ == "__main__":
    with sync_playwright() as pw:
        b = launch(pw)
        rec = Recorder(OUT)
        try:
            run(b, rec)
        except Exception:
            traceback.print_exc()
            if rec.page:
                rec.page.screenshot(path="_x/fail.png")
                open("_x/fail.txt", "w", encoding="utf-8").write(rec.page.locator("body").aria_snapshot())
            sys.exit(1)
        finally:
            rec.save()
            b.close()
