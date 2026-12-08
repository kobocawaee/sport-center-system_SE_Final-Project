"""流程 B 錄影：計次卡入場。接在流程 A 之後（同一資料庫）。"""
import re
import subprocess
import sys
import traceback
from playwright.sync_api import sync_playwright
from rec import Actor, Recorder, Panel, launch, clock_set, tick

OUT = "rec_b"
SC = r"D:\Grad_Study\中央碩一課程\4_軟體工程\軟體工程期末分組作品\sports-center"


def R(page, role, name, exact=False):
    return page.get_by_role(role, name=name, exact=exact)


def member_no_of(actor):
    actor.goto("/m/profile", wait=300)
    return actor.page.get_by_role("region", name="會員 QR 卡").locator("p").first.inner_text().strip()


def entry(fd, q, no, mode="入場"):
    fd.click(R(q, "tab", mode), after=400)
    box = q.get_by_role("tabpanel", name=mode).get_by_role("textbox", name="會員編號")
    fd.type(box, no)
    fd.click(q.get_by_role("tabpanel", name=mode).get_by_role("button", name=mode, exact=True), after=1500)


def home_gym(panel, ms=2500):
    a = panel.a
    a.goto("/", wait=600)
    card = a.page.get_by_role("region", name="現在人多嗎？").get_by_role("listitem").filter(has_text="健身房")
    a.move_to(card)
    a.highlight(card, ms)
    a.clear_hl()


def run(b, rec):
    clock_set("2026-11-05T10:00:00+08:00")
    # ---- B-1 註冊（不錄） ----
    g = Actor(b, rec, "訪客")
    g.goto("/register", wait=300)
    for k, v in [("姓名", "陳大明"), ("生日", "1990-06-15"), ("電話", "0912000111"),
                 ("Email", "daming@example.com"), ("密碼", "Abc12345")]:
        g.page.get_by_role("textbox", name=k).fill(v)
    g.page.get_by_role("button", name="註冊").click()
    g.pause(1500)
    g.close()

    dm = Actor(b, rec, "會員 大明")
    dm.login_member("daming@example.com", "Abc12345")
    p = dm.page
    dm_no = member_no_of(dm)
    sn = Actor(b, rec, "會員 示範長者")
    sn.login_member("demo.senior@example.com", "Demo1234")
    sn_no = member_no_of(sn)
    print("DAMING", dm_no, "SENIOR", sn_no)

    fd = Actor(b, rec, "櫃台人員")
    fd.login_staff("demo_front_desk", "Demo1234")
    q = fd.page
    panel = Panel(b, rec)

    # ---------- 2-1 購買 10 次卡 ----------
    dm.show()
    dm.goto("/m/tickets", wait=700)
    rec.mark("2-1")
    card = p.get_by_role("listitem").filter(has=p.get_by_role("heading", name="健身房10次卡"))
    dm.move_to(card)
    dm.highlight(card, 2200)
    dm.clear_hl()
    dm.click(R(p, "link", "購買 健身房10次卡"), after=1200)
    dm.click(R(p, "button", "付款成功"), after=2200)
    rec.mark("2-1b")
    dm.goto("/m/records?tab=tickets", wait=1000)
    if R(p, "tab", "票券與入場").get_attribute("aria-selected") != "true":
        dm.click(R(p, "tab", "票券與入場"), after=800)
    dm.highlight(p.get_by_text(re.compile(r"剩餘次數")).first, 0)
    dm.highlight(p.get_by_text("2027/02/02").first, 2800)
    dm.clear_hl()
    rec.mark("2-1e")

    # ---------- 2-2 刷卡入場 ----------
    fd.show()
    fd.goto("/s/entry", wait=600)
    rec.mark("2-2")
    fd.move_to(R(q, "combobox", "目前服務場地"))
    R(q, "combobox", "目前服務場地").select_option(label="健身房")
    fd.pause(600)
    entry(fd, q, dm_no)
    fd.highlight(q.get_by_role("status").filter(has_text="允許入場").first, 2800)
    fd.clear_hl()
    rec.mark("2-2b")
    panel.a.show()
    home_gym(panel)
    rec.mark("2-2e")

    # ---- B-9~12 離場（不放影片，照做）----
    clock_set("2026-11-05T10:20:00+08:00")
    fd.relogin()
    fd.goto("/s/entry", wait=300)
    R(q, "combobox", "目前服務場地").select_option(label="健身房")
    fd.pause(300)
    q.get_by_role("tab", name="離場").click()
    q.get_by_role("tabpanel", name="離場").get_by_role("textbox", name="會員編號").fill(dm_no)
    q.get_by_role("tabpanel", name="離場").get_by_role("button", name="離場", exact=True).click()
    fd.pause(1200)
    print("leave:", q.get_by_role("status").all_inner_texts())

    # ---------- 2-3 櫃台售票（長者 5 折）----------
    fd.show()
    fd.goto("/s/tickets", wait=600)
    rec.mark("2-3")
    fd.type(R(q, "textbox", "會員編號"), sn_no)
    fd.click(R(q, "button", "查詢"), after=1500)
    opt = q.get_by_text("健身房10次卡").first
    fd.move_to(opt)
    fd.click(opt, after=800)
    fd.highlight(q.locator("s, del").first, 0) if q.locator("s, del").count() else None
    fd.highlight(q.get_by_text(re.compile(r"NT\$ 500")).first, 2500)
    fd.clear_hl()
    fd.click(R(q, "button", re.compile(r"確認收款")), after=1200)
    dlg = q.get_by_role("alertdialog").or_(q.get_by_role("dialog"))
    if dlg.count() and dlg.get_by_role("button", name=re.compile("確認")).count():
        fd.click(dlg.get_by_role("button", name=re.compile("確認")).last, after=1200)
    fd.highlight(q.get_by_text(re.compile(r"已收款")).first, 2200)
    fd.clear_hl()
    rec.mark("2-3e")

    # ---------- 2-4 滿場 ----------
    clock_set("2026-11-05T10:30:00+08:00")
    out = subprocess.run(["docker", "compose", "exec", "-T", "api", "python", "-m", "app.cli", "seed-full-gym"],
                         cwd=SC, capture_output=True, text=True, encoding="utf-8")
    print("seed-full-gym:", out.stdout, out.stderr)
    panel.a.show()
    rec.mark("2-4")
    home_gym(panel, 2200)
    rec.mark("2-4a")
    fd.relogin()
    fd.show()
    fd.goto("/s/entry", wait=500)
    R(q, "combobox", "目前服務場地").select_option(label="健身房")
    fd.pause(400)
    rec.mark("2-4b")
    entry(fd, q, dm_no)
    fd.highlight(q.get_by_text(re.compile(r"60／60")).first, 2500)
    fd.clear_hl()
    rec.mark("2-4c")
    panel.a.show()
    home_gym(panel, 2500)
    rec.mark("2-4d")
    fd.show()
    fd.pause(300)
    entry(fd, q, sn_no)
    fd.highlight(q.get_by_text(re.compile(r"人數已滿")).first, 3000)
    fd.clear_hl()
    rec.mark("2-4e")

    # ---------- 2-5 閉館 ----------
    panel.show()
    rec.mark("2-5")
    panel.set("2026-11-05T22:00")
    panel.tick()
    rec.mark("2-5a")
    panel.p.keyboard.press("Escape")
    home_gym(panel, 2200)
    rec.mark("2-5b")
    dm.relogin()
    dm.show()
    dm.goto("/m/records?tab=tickets", wait=1000)
    if R(p, "tab", "票券與入場").get_attribute("aria-selected") != "true":
        dm.click(R(p, "tab", "票券與入場"), after=800)
    t = p.get_by_text(re.compile(r"22:00")).first
    dm.move_to(t)
    dm.highlight(t, 2800)
    dm.clear_hl()
    rec.mark("2-5e")
    open(f"{OUT}/nos.txt", "w").write(f"{dm_no} {sn_no}")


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
