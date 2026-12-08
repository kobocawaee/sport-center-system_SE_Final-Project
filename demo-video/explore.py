"""探查用：python explore.py <member|staff|none> <帳號> <路徑> [截圖檔]，印出 aria snapshot。"""
import sys
from playwright.sync_api import sync_playwright
from rec import Actor, Recorder, launch

kind, user, path = sys.argv[1:4]
shot = sys.argv[4] if len(sys.argv) > 4 else None
with sync_playwright() as p:
    b = launch(p)
    a = Actor(b, Recorder("_explore"), "x")
    if kind == "member":
        a.login_member(user, "Demo1234" if user.startswith("demo") else "Abc12345")
    elif kind == "staff":
        a.login_staff(user, "Demo1234")
    a.goto(path, wait=1500)
    print(a.page.locator("body").aria_snapshot())
    if shot:
        a.page.screenshot(path=shot)
    b.close()
