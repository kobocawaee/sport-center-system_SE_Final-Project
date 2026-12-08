"""錄影共用工具：CDP screencast 擷取高畫質畫面、假游標、紅框標示、時鐘控制。"""
import base64
import json
import os
import time
import urllib.request

from playwright.sync_api import sync_playwright, Page, BrowserContext, Locator

BASE = "http://localhost:5173"
API = "http://localhost:8000"
VIEW_W, VIEW_H, DSF = 1280, 720, 1.5  # 1280x720 CSS px × 1.5 = 1920x1080 實際像素（等同 150% 縮放）

CURSOR_JS = r"""
(() => {
  if (window.__fakeCursor) return;
  window.__fakeCursor = true;
  const mk = () => {
    if (!document.body) { requestAnimationFrame(mk); return; }
    const c = document.createElement('div');
    c.id = '__cursor';
    c.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M3 2 L3 20 L8 15 L11.5 22 L14.5 20.6 L11 14 L18 14 Z" fill="#fff" stroke="#111" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, {position:'fixed', left:'-50px', top:'-50px', zIndex:2147483647, pointerEvents:'none', width:'26px', height:'26px', filter:'drop-shadow(0 1px 2px rgba(0,0,0,.4))'});
    document.body.appendChild(c);
    const p = JSON.parse(sessionStorage.getItem('__cur') || 'null');
    if (p) { c.style.left = p[0]+'px'; c.style.top = p[1]+'px'; }
    document.addEventListener('mousemove', e => {
      c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px';
      sessionStorage.setItem('__cur', JSON.stringify([e.clientX, e.clientY]));
    }, true);
    document.addEventListener('mousedown', e => {
      const r = document.createElement('div');
      Object.assign(r.style, {position:'fixed', left:(e.clientX-18)+'px', top:(e.clientY-18)+'px', width:'36px', height:'36px', borderRadius:'50%', background:'rgba(255,200,0,.55)', border:'2px solid rgba(230,150,0,.9)', zIndex:2147483646, pointerEvents:'none', transition:'transform .45s ease-out, opacity .45s ease-out'});
      document.body.appendChild(r);
      requestAnimationFrame(() => { r.style.transform = 'scale(1.8)'; r.style.opacity = '0'; });
      setTimeout(() => r.remove(), 600);
    }, true);
  };
  mk();
})();
"""


def api_json(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"null")


def clock_set(iso):  # e.g. "2026-11-05T10:00:00+08:00"
    return api_json("POST", "/api/dev/clock", {"action": "set", "at": iso})


def clock_now():
    return api_json("GET", "/api/dev/clock")["now"]


def tick():
    return api_json("POST", "/api/dev/scheduler/tick")


class Recorder:
    """把多個 page 的畫面依時間收進同一串影格；同一時間只錄一個 page。"""

    def __init__(self, outdir):
        self.outdir = outdir
        os.makedirs(os.path.join(outdir, "frames"), exist_ok=True)
        self.frames = []  # (t, filename)
        self.marks = []   # (t, name)
        self.cdp = None
        self.page = None
        self.n = 0

    def _on_frame(self, params):
        self.n += 1
        fn = f"f{self.n:06d}.jpg"
        with open(os.path.join(self.outdir, "frames", fn), "wb") as f:
            f.write(base64.b64decode(params["data"]))
        self.frames.append((params["metadata"]["timestamp"], fn))
        try:
            self.cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]})
        except Exception:
            pass

    def attach(self, page: Page):
        if self.page is page:
            return
        self.detach()
        page.bring_to_front()
        self.page = page
        self.cdp = page.context.new_cdp_session(page)
        self.cdp.on("Page.screencastFrame", self._on_frame)
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92,
                                               "maxWidth": 1920, "maxHeight": 1080, "everyNthFrame": 1})
        page.wait_for_timeout(300)

    def detach(self):
        if self.cdp:
            try:
                self.cdp.send("Page.stopScreencast")
                self.cdp.detach()
            except Exception:
                pass
        self.cdp = None
        self.page = None

    def mark(self, name):
        if self.page:
            self.page.wait_for_timeout(50)
        self.marks.append((time.time(), name))
        print("MARK", name, flush=True)

    def save(self):
        self.detach()
        with open(os.path.join(self.outdir, "frames.json"), "w", encoding="utf-8") as f:
            json.dump({"frames": self.frames, "marks": self.marks}, f, ensure_ascii=False)


class Actor:
    """一個角色＝一個 browser context＋一個 page。"""

    def __init__(self, browser, rec: Recorder, label):
        self.rec = rec
        self.label = label
        self.ctx: BrowserContext = browser.new_context(
            viewport={"width": VIEW_W, "height": VIEW_H}, device_scale_factor=DSF,
            locale="zh-TW", timezone_id="Asia/Taipei")
        self.ctx.add_init_script(CURSOR_JS)
        self.page: Page = self.ctx.new_page()
        self.page.set_default_timeout(15000)
        self.mx, self.my = VIEW_W / 2, VIEW_H / 2

    # ---- 登入（不錄影，直接打 API，cookie 存在 context）----
    def login_member(self, email, pw):
        r = self.ctx.request.post(BASE + "/api/v1/auth/member/login", data={"email": email, "password": pw})
        assert r.ok, r.text()
        self.creds = ("member", email, pw)

    def login_staff(self, username, pw):
        r = self.ctx.request.post(BASE + "/api/v1/auth/staff/login", data={"username": username, "password": pw})
        assert r.ok, r.text()
        self.creds = ("staff", username, pw)

    def relogin(self):
        kind, u, pw = self.creds
        (self.login_member if kind == "member" else self.login_staff)(u, pw)

    # ---- 錄影控制 ----
    def show(self):
        self.rec.attach(self.page)
        return self

    def goto(self, path, wait=900):
        self.page.goto(BASE + path)
        self.page.wait_for_load_state("networkidle")
        self.page.mouse.move(self.mx, self.my)
        self.page.wait_for_timeout(wait)

    def pause(self, ms):
        self.page.wait_for_timeout(ms)

    # ---- 擬真滑鼠 ----
    def move_to(self, loc: Locator, steps=18):
        loc.scroll_into_view_if_needed()
        self.page.wait_for_timeout(150)
        b = loc.bounding_box()
        tx, ty = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
        self.page.mouse.move(tx, ty, steps=steps)
        self.mx, self.my = tx, ty

    def click(self, loc: Locator, before=350, after=700):
        loc = loc.first if hasattr(loc, "first") else loc
        self.move_to(loc)
        self.page.wait_for_timeout(before)
        self.page.mouse.down()
        self.page.mouse.up()
        self.page.wait_for_timeout(after)

    def type(self, loc: Locator, text, delay=45):
        self.click(loc, before=200, after=150)
        loc.first.fill("")
        self.page.keyboard.type(text, delay=delay)
        self.page.wait_for_timeout(250)

    def fill(self, loc: Locator, text):
        self.click(loc, before=150, after=100)
        loc.first.fill(text)
        self.page.wait_for_timeout(200)

    def highlight(self, loc: Locator, ms=None, color="#e11d48", pad=6):
        loc = loc.first
        loc.scroll_into_view_if_needed()
        self.page.wait_for_timeout(100)
        b = loc.bounding_box()
        self.page.evaluate("""([x,y,w,h,c,p]) => {
            const d = document.createElement('div'); d.className='__hl';
            Object.assign(d.style,{position:'fixed',left:(x-p)+'px',top:(y-p)+'px',width:(w+2*p)+'px',height:(h+2*p)+'px',
              border:'4px solid '+c,borderRadius:'10px',boxShadow:'0 0 0 4px rgba(255,255,255,.7), 0 0 18px '+c,
              zIndex:2147483640,pointerEvents:'none',transform:'scale(1.25)',opacity:'0',transition:'all .35s ease-out'});
            document.body.appendChild(d);
            requestAnimationFrame(()=>{d.style.transform='scale(1)';d.style.opacity='1';});
        }""", [b["x"], b["y"], b["width"], b["height"], color, pad])
        if ms:
            self.page.wait_for_timeout(ms)

    def clear_hl(self):
        self.page.evaluate("document.querySelectorAll('.__hl').forEach(e=>e.remove())")

    def close(self):
        self.ctx.close()


class Panel:
    """在首頁（免登入）操作時間控制面板，給觀眾看快轉。"""

    def __init__(self, browser, rec):
        self.a = Actor(browser, rec, "時間控制面板")
        self.p = self.a.page

    def show(self):
        self.a.show()
        self.a.goto("/", wait=600)
        btn = self.p.get_by_role("button", name="展開時間控制（開發用）")
        if btn.count():
            self.a.click(btn, after=600)
        return self

    def region(self):
        return self.p.get_by_role("region", name="時間控制（開發用）")

    def set(self, local):  # "2026-11-06T17:50"
        self.a.click(self.p.get_by_label("設定時間"), after=200)
        self.p.get_by_label("設定時間").fill(local)
        self.a.pause(500)
        self.a.click(self.p.get_by_role("button", name="設定", exact=True), after=1200)

    def advance(self, minutes):
        self.a.fill(self.p.get_by_label("快轉分鐘數"), str(minutes))
        self.a.pause(300)
        self.a.click(self.p.get_by_role("button", name="快轉（分鐘）"), after=1200)

    def tick(self):
        self.a.click(self.p.get_by_role("button", name="觸發 tick"), after=1800)


def launch(p, headless=True):
    return p.chromium.launch(headless=headless, args=["--hide-scrollbars", "--font-render-hinting=none"])
