"""段落 4 管理端。接在流程 C 之後。"""
import re
import sys
import traceback
from playwright.sync_api import sync_playwright
from rec import Actor, Recorder, launch, clock_set

OUT = "rec_d"


def R(page, role, name, exact=False):
    return page.get_by_role(role, name=name, exact=exact)


def run(b, rec):
    clock_set("2026-11-07T15:00:00+08:00")
    ops = Actor(b, rec, "營運主管"); ops.login_staff("demo_ops", "Demo1234")
    adm = Actor(b, rec, "系統管理員"); adm.login_staff("demo_admin", "Demo1234")
    o, a = ops.page, adm.page

    # ---------- 4-1 儀表板 ----------
    ops.show()
    ops.goto("/s/dashboard", wait=1200)
    rec.mark("4-1")
    ops.highlight(o.get_by_role("region", name="場地使用率"), 2500)
    ops.clear_hl()
    o.mouse.wheel(0, 500)
    ops.pause(900)
    rev = o.get_by_role("region", name="營收")
    if rev.count() == 0:
        rev = o.get_by_text(re.compile("總營收")).first
    ops.move_to(rev)
    ops.highlight(o.get_by_text(re.compile("總營收＝付款")).first, 0)
    ops.highlight(o.get_by_text(re.compile(r"課程滿班率")).first, 3000)
    ops.clear_hl()
    o.mouse.wheel(0, 600)
    ops.pause(1500)
    rec.mark("4-1e")

    # ---------- 4-2 規則參數 ----------
    ops.goto("/s/rule-params", wait=900)
    rec.mark("4-2")
    form = o.get_by_role("form", name="修改繳費期限")
    ops.highlight(form.get_by_text(re.compile("允許範圍")), 1500)
    ops.clear_hl()
    box = form.get_by_role("textbox", name="繳費期限")
    ops.type(box, "9999")
    ops.click(form.get_by_role("button", name="儲存"), after=1500)
    err = form.get_by_role("alert")
    if err.count() == 0:
        err = o.get_by_role("alert").first
    ops.highlight(err.first, 2500)
    ops.clear_hl()
    ops.type(box, "48")
    ops.click(form.get_by_role("button", name="儲存"), after=1500)
    ops.highlight(form, 2500)
    ops.clear_hl()
    rec.mark("4-2e")

    # ---------- 4-3 蒙太奇 ----------
    for path, name, actor in [("/s/venues", "場地管理", adm), ("/s/pricing", "價格設定", ops),
                              ("/s/ticket-types", "票種設定", ops), ("/s/staff", "員工管理", adm)]:
        actor.show()
        actor.goto(path, wait=700)
        rec.mark("4-3 " + name)
        actor.pause(2600)
    rec.mark("4-3e")
    # 換回原值
    ops.goto("/s/rule-params", wait=500)
    f = o.get_by_role("form", name="修改繳費期限")
    f.get_by_role("textbox", name="繳費期限").fill("24")
    f.get_by_role("button", name="儲存").click()
    ops.pause(800)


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
