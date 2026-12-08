"""流程 C 錄影：課程候補、遞補、缺席停權、撤銷、退費。前提：seed-flow-c 已跑（snap c_seeded）。"""
import re
import sys
import traceback
from playwright.sync_api import sync_playwright
from rec import Actor, Recorder, Panel, launch, clock_set, tick
from seg_b import member_no_of, entry

OUT = "rec_c"


def R(page, role, name, exact=False):
    return page.get_by_role(role, name=name, exact=exact)


def confirm_dialog(actor, page, name_re, after=1500):
    dlg = page.get_by_role("alertdialog").or_(page.get_by_role("dialog"))
    actor.pause(700)
    actor.click(dlg.get_by_role("button", name=name_re).last, after=after)


def book_venue(actor, page, day, hour):
    actor.goto("/m/venues", wait=600)
    actor.click(R(page, "button", re.compile(r"^" + day.replace("/", r"\/"))))
    actor.pause(400)
    actor.click(R(page, "gridcell", re.compile(r"^羽球場A，" + day.replace("/", r"\/") + " " + hour)), after=700)
    actor.click(R(page, "button", "確認預約"), after=1500)


def run(b, rec):
    clock_set("2026-11-05T10:00:00+08:00")
    A = Actor(b, rec, "會員 A 林小雅"); A.login_member("demo.flowc.a@example.com", "Demo1234")
    C = Actor(b, rec, "會員 C 張志豪"); C.login_member("demo.flowc.c@example.com", "Demo1234")
    D = Actor(b, rec, "會員 D 李大同"); D.login_member("demo.flowc.d@example.com", "Demo1234")
    E = Actor(b, rec, "會員 E 陳美玲"); E.login_member("demo.flowc.e@example.com", "Demo1234")
    d_no = member_no_of(D)
    e_no = member_no_of(E)
    print("D", d_no, "E", e_no)
    coach = Actor(b, rec, "教練"); coach.login_staff("demo_coach", "Demo1234")
    fd = Actor(b, rec, "櫃台人員"); fd.login_staff("demo_front_desk", "Demo1234")
    panel = Panel(b, rec)
    cp, ap, dp, ep, kp, fp = C.page, A.page, D.page, E.page, coach.page, fd.page

    # ---------- 3-1 額滿 → 候補 ----------
    C.show()
    C.goto("/m/courses", wait=700)
    rec.mark("3-1")
    card = cp.get_by_role("listitem").filter(has=cp.get_by_role("heading", name="晨間瑜伽", exact=True))
    C.move_to(card)
    C.highlight(card.get_by_text("額滿", exact=True), 2200)
    C.clear_hl()
    C.click(card.get_by_role("button", name=re.compile("^加入候補")), after=800)
    confirm_dialog(C, cp, "確認加入候補")
    C.highlight(card.get_by_text(re.compile("候補順位")).first, 2500)
    C.clear_hl()
    rec.mark("3-1e")

    # ---------- 3-2 A 取消 → C 遞補 → 付款 ----------
    panel.show()
    rec.mark("3-2")
    panel.set("2026-11-06T10:00")
    rec.mark("3-2a")
    A.relogin()
    A.show()
    A.goto("/m/records?tab=courses", wait=900)
    A.click(R(ap, "button", re.compile("^取消報名")), after=800)
    confirm_dialog(A, ap, "確認取消報名", after=1500)
    A.highlight(ap.get_by_text(re.compile(r"已退款")).first, 2800)
    A.clear_hl()
    rec.mark("3-2b")
    C.relogin()
    C.show()
    C.goto("/m/notifications", wait=900)
    n = cp.get_by_text(re.compile("已有名額")).first
    C.move_to(n)
    C.highlight(n, 3000)
    C.clear_hl()
    rec.mark("3-2c")
    clock_set("2026-11-06T10:05:00+08:00")
    C.goto("/m/records?tab=courses", wait=900)
    C.click(R(cp, "link", re.compile("前往付款")).or_(R(cp, "button", re.compile("前往付款"))), after=1200)
    C.click(R(cp, "button", "付款成功"), after=1800)
    C.goto("/m/records?tab=courses", wait=900)
    C.highlight(cp.get_by_text("已報名", exact=True).first, 2500)
    C.clear_hl()
    rec.mark("3-2e")

    # ---------- 3-3 點名 ----------
    panel.show()
    rec.mark("3-3")
    panel.set("2026-11-07T14:10")
    panel.tick()
    rec.mark("3-3a")
    coach.relogin()
    coach.show()
    coach.goto("/s/schedule", wait=800)
    coach.click(R(kp, "link", re.compile("查看名單 晨間瑜伽")), after=1200)
    rec.mark("3-3b")
    row_d = kp.get_by_role("row").filter(has_text="李大同")
    row_c = kp.get_by_role("row").filter(has_text="張志豪")
    if row_d.count() == 0:
        row_d = kp.get_by_role("listitem").filter(has_text="李大同")
        row_c = kp.get_by_role("listitem").filter(has_text="張志豪")
    coach.click(row_d.get_by_text("缺席", exact=True).or_(row_d.get_by_role("radio", name=re.compile("缺席"))).first, after=600)
    coach.click(row_c.get_by_text("出席", exact=True).or_(row_c.get_by_role("radio", name=re.compile("出席"))).first, after=600)
    coach.click(R(kp, "button", "送出點名"), after=1500)
    coach.highlight(kp.get_by_text(re.compile(r"出席 1")).first, 2200)
    coach.clear_hl()
    rec.mark("3-3e")

    # ---------- 3-4 D 停權、預約被拒 ----------
    D.relogin()
    D.show()
    D.goto("/m/profile", wait=900)
    rec.mark("3-4")
    reg = dp.get_by_role("region", name="違規點數")
    D.move_to(reg)
    D.highlight(dp.get_by_text(re.compile("停權至")).first, 2800)
    D.clear_hl()
    rec.mark("3-4a")
    clock_set("2026-11-07T14:15:00+08:00")
    book_venue(D, dp, "11/09", "10:00")
    D.highlight(dp.get_by_text(re.compile("被停權至")).first, 3000)
    D.clear_hl()
    rec.mark("3-4e")

    # ---- C-22 停權中仍可入場（不放影片）----
    clock_set("2026-11-07T14:20:00+08:00")
    fd.relogin()
    fd.goto("/s/entry", wait=300)
    R(fp, "combobox", "目前服務場地").select_option(label="健身房")
    fp.get_by_role("tabpanel", name="入場").get_by_role("textbox", name="會員編號").fill(d_no)
    fp.get_by_role("tabpanel", name="入場").get_by_role("button", name="入場", exact=True).click()
    fd.pause(1200)
    print("entry D:", fp.get_by_role("status").all_inner_texts())

    # ---------- 3-5 撤銷違規 ----------
    clock_set("2026-11-07T14:30:00+08:00")
    fd.relogin()
    fd.show()
    fd.goto("/s/violations", wait=700)
    rec.mark("3-5")
    fd.type(R(fp, "textbox", "會員編號"), d_no)
    fd.click(R(fp, "button", "查詢"), after=1500)
    fd.highlight(fp.get_by_text(re.compile("停權中")).first, 2000)
    fd.clear_hl()
    rows = fp.get_by_role("list", name="違規紀錄列表").get_by_role("listitem")
    fd.click(rows.first.get_by_role("button", name=re.compile("撤銷")), after=800)
    dlg = fp.get_by_role("alertdialog").or_(fp.get_by_role("dialog"))
    box = dlg.get_by_label(re.compile("撤銷原因"))
    fd.type(box, "教練誤標，經確認當天有到課", delay=60)
    fd.highlight(box, 1500)
    fd.clear_hl()
    fd.click(dlg.get_by_role("button", name="確認撤銷"), after=1800)
    fd.highlight(fp.get_by_text(re.compile("已撤銷")).first, 2500)
    fd.clear_hl()
    rec.mark("3-5b")
    D.relogin()
    D.show()
    book_venue(D, dp, "11/09", "10:00")
    D.highlight(dp.get_by_role("complementary", name="預約摘要"), 2800)
    D.clear_hl()
    rec.mark("3-5e")

    # ---------- 3-6 計次卡退費 ----------
    clock_set("2026-11-07T14:40:00+08:00")
    E.relogin()
    E.show()
    E.goto("/m/records?tab=tickets", wait=900)
    rec.mark("3-6")
    row = ep.get_by_role("row").filter(has_text="健身房10次卡")
    E.highlight(row.get_by_role("cell").nth(1), 2000)
    E.clear_hl()
    E.click(row.get_by_role("button", name=re.compile("申請退費")), after=1200)
    dlg = ep.get_by_role("alertdialog").or_(ep.get_by_role("dialog"))
    E.highlight(dlg.get_by_text(re.compile(r"450")).first, 3000)
    E.clear_hl()
    E.click(dlg.get_by_role("button", name=re.compile("確認退費")), after=1800)
    E.highlight(ep.get_by_text("已退費").first, 2500)
    E.clear_hl()
    rec.mark("3-6b")
    E.click(R(ep, "tab", "付款紀錄"), after=1200)
    E.highlight(ep.get_by_text(re.compile(r"450")).first, 2500)
    E.clear_hl()
    rec.mark("3-6e")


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
