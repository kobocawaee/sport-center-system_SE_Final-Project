"""負載測試（Story 10.4 AC6）：300 個使用者同時操作主要 API，記錄 95% 回應時間與錯誤率。

偏離 epics 之處：epics 寫「以 hey」，本專案改用 Python＋httpx（不新增工具）。

【安全】絕不能打在開發資料庫。腳本啟動時檢查：APP_ENV 必須是 demo、DATABASE_URL 的資料庫名必須是 sports_demo、
目標網址必須是本機，且必須在 api 容器內執行（環境變數只描述執行腳本的程序，在主機上不能代表 api 連的資料庫）；任一不符直接結束（結束碼 2），不送任何請求：
    docker compose exec -T api python tools/load_test.py
準備與還原指令見 docs/test/load-test.md。

流程：
  1. 準備（不計入量測）：dev 時鐘定在 2026-11-05 10:00；建立「負載測試課程」與 15 個場次（每場 20 個名額，共 300 個）；
     註冊 300 位會員並登入。
  2. 量測：300 位使用者同時開始，每人依序做 查空檔 → 預約 → 購票 → 入場 → 報名，每個請求都計時。
  3. 結束：重設 dev 時鐘，輸出報告。
錯誤率定義：2xx 為成功；VENUE_FULL／SESSION_FULL／RESERVATION_OVERLAP 是「預期的業務拒絕」（容量就是那麼多），
另列、不算錯誤；5xx、逾時、連線失敗、其他非預期狀態碼才算錯誤。
"""
from __future__ import annotations

import argparse
import asyncio
import math
import os
import statistics
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

import httpx

API = "/api/v1"
NOW = "2026-11-05T10:00:00+08:00"
PASSWORD = "Load1234a"
EXPECTED_REJECT = {"VENUE_FULL", "SESSION_FULL", "RESERVATION_OVERLAP"}
SEATS = 20  # 教室容量 20（seat_limit 不可超過）；300 人需 15 個場次
ACTIONS = ("查空檔", "預約", "購票", "入場", "報名")
RESERVABLE = ("羽球場A", "羽球場B", "桌球室")


def in_api_container() -> bool:
    """是否在 api 容器內執行：容器有 /.dockerenv，且本檔在容器掛載的 /srv/backend/ 底下。"""
    return Path("/.dockerenv").exists() and Path(__file__).resolve().is_relative_to("/srv/backend")


def guard(base_url: str) -> str | None:
    """回傳不通過的原因；通過回 None。

    環境變數只描述「執行這支腳本的程序」，在主機上執行時它與 api 實際連的資料庫沒有關係
    （例如 PowerShell 殘留 demo 設定、api 卻連著 sports_dev），所以必須在 api 容器內執行。
    """
    if not in_api_container():
        return "必須在 api 容器內執行：docker compose exec -T api python tools/load_test.py（不可在主機直接執行）"
    if os.environ.get("APP_ENV") != "demo":
        return f"APP_ENV 必須是 demo（目前是 {os.environ.get('APP_ENV')!r}）；請依 docs/test/load-test.md 以 demo 模式啟動 api"
    db = urlparse(os.environ.get("DATABASE_URL", "")).path.lstrip("/")
    if db != "sports_demo":
        return f"DATABASE_URL 的資料庫必須是 sports_demo（目前是 {db!r}）；絕不能在 sports_dev 上跑"
    host = urlparse(base_url).hostname
    if host not in ("localhost", "127.0.0.1"):
        return f"目標必須是本機（目前是 {host!r}）"
    return None


class Recorder:
    def __init__(self) -> None:
        self.rows: list[tuple[str, float, str, str]] = []  # (action, seconds, kind, detail)

    def add(self, action: str, secs: float, kind: str, detail: str = "") -> None:
        self.rows.append((action, secs, kind, detail))


def classify(res: httpx.Response) -> tuple[str, str]:
    if res.status_code < 300:
        return "ok", ""
    code = ""
    try:
        code = res.json().get("error", {}).get("code", "")
    except Exception:  # noqa: BLE001
        pass
    if res.status_code < 500 and code in EXPECTED_REJECT:
        return "rejected", code
    return "error", f"{res.status_code} {code}".strip()


async def timed(rec: Recorder, action: str, coro_fn):
    t0 = time.perf_counter()
    try:
        res = await coro_fn()
    except httpx.HTTPError as e:
        rec.add(action, time.perf_counter() - t0, "error", f"{type(e).__name__}")
        return None
    kind, detail = classify(res)
    rec.add(action, time.perf_counter() - t0, kind, detail)
    return res


def pct(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    s = sorted(values)
    k = max(0, min(len(s) - 1, math.ceil(q * len(s)) - 1))  # nearest-rank
    return s[k]


async def prepare(base: str, users: int, tag: str):
    """回傳 (staff 用戶端, 票種 id, 場次 ids, 場地 {名稱: id}, 會員 [(client, member_no)])。"""
    limits = httpx.Limits(max_connections=400, max_keepalive_connections=400)
    timeout = httpx.Timeout(60.0)

    def new_client() -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=base, timeout=timeout, limits=limits)

    async def staff_login(username: str) -> httpx.AsyncClient:
        c = new_client()
        r = await c.post(f"{API}/auth/staff/login", json={"username": username, "password": "Demo1234"})
        if r.status_code != 200:
            raise SystemExit(f"員工 {username} 登入失敗（要先 create-admin 與 seed-demo）：{r.status_code} {r.text}")
        return c

    clock_client = new_client()
    r = await clock_client.post("/api/dev/clock", json={"action": "set", "at": NOW})
    await clock_client.aclose()
    if r.status_code != 200:
        raise SystemExit(f"設定 dev 時鐘失敗（api 要以 APP_ENV=demo、ENABLE_DEV_TOOLS=true 啟動）：{r.status_code} {r.text}")
    ops, desk = await staff_login("demo_ops"), await staff_login("demo_front_desk")
    venues = {v["name"]: v["id"] for v in (await ops.get(f"{API}/venues")).json()}
    for need in (*RESERVABLE, "健身房", "瑜伽教室"):
        if need not in venues:
            raise SystemExit(f"找不到示範場地 {need}（要先 seed-demo）")
    tickets = (await ops.get(f"{API}/ticket-types")).json()
    ticket = next((t["id"] for t in tickets if t["name"] == "健身房10次卡"), None)
    if ticket is None:
        raise SystemExit("找不到票種「健身房10次卡」（要先 seed-demo）")
    coaches = (await ops.get(f"{API}/coaches")).json()
    coach = next((c["id"] for c in coaches if c["name"] == "示範教練"), coaches[0]["id"] if coaches else None)
    if coach is None:
        raise SystemExit("找不到教練（要先 seed-demo）")

    r = await ops.post(f"{API}/courses", json={"name": f"負載測試課程{tag}", "coach_id": coach, "classroom_id": venues["瑜伽教室"],
                                              "seat_limit": SEATS, "price": 400})
    if r.status_code != 201:
        raise SystemExit(f"建立課程失敗：{r.status_code} {r.text}")
    course = r.json()["id"]
    sessions = []
    per = math.ceil(users / SEATS)
    for i in range(per):
        d = date(2026, 11, 20) + timedelta(days=i)
        r = await ops.post(f"{API}/courses/{course}/sessions", json={"start_at": f"{d}T14:00:00+08:00", "end_at": f"{d}T15:00:00+08:00"})
        if r.status_code != 201:
            raise SystemExit(f"建立場次失敗：{r.status_code} {r.text}")
        sessions.append(r.json()["id"])

    sem = asyncio.Semaphore(8)  # 準備階段別把 api 壓垮：連線池雖已是 20＋30，註冊與登入的 argon2 很吃 CPU，一次全開會讓 api 排隊；量測階段才全部同時

    async def make_member(i: int):
        async with sem:
            c = new_client()
            email = f"load{tag}.{i:03d}@example.com"
            r = await c.post(f"{API}/members", json={"name": f"負載{i:03d}", "birth_date": "2000-01-02", "phone": f"09{tag[-4:]}{i:04d}"[:10],
                                                     "email": email, "password": PASSWORD})
            if r.status_code != 201:
                raise SystemExit(f"註冊失敗：{r.status_code} {r.text}")
            no = r.json()["member_no"]
            r = await c.post(f"{API}/auth/member/login", json={"email": email, "password": PASSWORD})
            if r.status_code != 200:
                raise SystemExit(f"登入失敗：{r.status_code} {r.text}")
            return c, no

    members = await asyncio.gather(*(make_member(i) for i in range(users)))
    return desk, ticket, sessions, venues, list(members)


async def one_user(i: int, client: httpx.AsyncClient, member_no: str, desk, ticket: int, sessions: list[int],
                   venues: dict[str, int], rec: Recorder, start: asyncio.Event) -> None:
    await start.wait()
    # 每人一個不重複的（場地, 日期, 整點），避免故意製造衝突：3 場地 × 14 小時 = 42／天
    venue = RESERVABLE[i % 3]
    slot = i // 3
    day = date(2026, 11, 6) + timedelta(days=slot // 14)
    hour = 8 + slot % 14
    await timed(rec, "查空檔", lambda: client.get(f"{API}/venues/{venues[venue]}/slots", params={"use_date": day.isoformat()}))
    await timed(rec, "預約", lambda: client.post(f"{API}/reservations", json={"venue_id": venues[venue], "start_at": f"{day}T{hour:02d}:00:00+08:00", "hours": 1}))
    await timed(rec, "購票", lambda: client.post(f"{API}/payments", json={"source_type": "member_ticket", "target": ticket, "outcome": "success"},
                                               headers={"Idempotency-Key": f"load-ticket-{member_no}"}))
    await timed(rec, "入場", lambda: desk.post(f"{API}/venues/{venues['健身房']}/entry-scan", json={"member_no": member_no}))
    await timed(rec, "報名", lambda: client.post(f"{API}/payments", json={"source_type": "enrollment", "target": sessions[i % len(sessions)], "outcome": "success"},
                                               headers={"Idempotency-Key": f"load-enroll-{member_no}"}))


def report(rec: Recorder, users: int, wall: float) -> str:
    rows = rec.rows
    total = len(rows)
    ok = sum(1 for r in rows if r[2] == "ok")
    rej = sum(1 for r in rows if r[2] == "rejected")
    err = [r for r in rows if r[2] == "error"]
    lat = [r[1] for r in rows]
    lines = [
        f"使用者數：{users}（同時開始）　請求總數：{total}　量測耗時：{wall:.2f} 秒　吞吐量：{total / wall:.1f} 請求/秒",
        f"成功 {ok}（{ok / total:.1%}）　預期的業務拒絕 {rej}（{rej / total:.1%}）　錯誤 {len(err)}（**錯誤率 {len(err) / total:.2%}**）",
        f"全部請求回應時間：p50 {pct(lat, .50) * 1000:.0f} ms　**p95 {pct(lat, .95) * 1000:.0f} ms**　p99 {pct(lat, .99) * 1000:.0f} ms　"
        f"最大 {max(lat) * 1000:.0f} ms　平均 {statistics.fmean(lat) * 1000:.0f} ms",
        "",
        "| 動作 | 請求數 | 成功 | 業務拒絕 | 錯誤 | p50 (ms) | p95 (ms) | 最大 (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for a in ACTIONS:
        sub = [r for r in rows if r[0] == a]
        if not sub:
            continue
        s = [r[1] for r in sub]
        lines.append(f"| {a} | {len(sub)} | {sum(r[2] == 'ok' for r in sub)} | {sum(r[2] == 'rejected' for r in sub)} | "
                     f"{sum(r[2] == 'error' for r in sub)} | {pct(s, .5) * 1000:.0f} | {pct(s, .95) * 1000:.0f} | {max(s) * 1000:.0f} |")
    if rej:
        lines += ["", "預期的業務拒絕明細：" + "、".join(f"{a}/{d} ×{sum(1 for r in rows if r[0] == a and r[2] == 'rejected' and r[3] == d)}"
                                               for a, d in sorted({(r[0], r[3]) for r in rows if r[2] == 'rejected'}))]
    if err:
        lines += ["", "錯誤明細：" + "、".join(f"{a}/{d} ×{sum(1 for r in err if r[0] == a and r[3] == d)}" for a, d in sorted({(r[0], r[3]) for r in err}))]
    return "\n".join(lines)


async def main_async(args) -> int:
    base = args.base_url.rstrip("/")
    tag = str(int(time.time()))[-6:]
    reset = httpx.AsyncClient(base_url=base, timeout=30.0)
    try:
        print(f"準備中：建立課程與 {args.users} 位會員（不計入量測）…", flush=True)
        desk, ticket, sessions, venues, members = await prepare(base, args.users, tag)
        rec, start = Recorder(), asyncio.Event()
        tasks = [asyncio.create_task(one_user(i, c, no, desk, ticket, sessions, venues, rec, start)) for i, (c, no) in enumerate(members)]
        await asyncio.sleep(0.5)
        print(f"開始量測：{args.users} 位使用者同時操作…", flush=True)
        t0 = time.perf_counter()
        start.set()
        await asyncio.gather(*tasks)
        wall = time.perf_counter() - t0
        print("\n" + report(rec, args.users, wall))
        return 0
    finally:
        try:
            await reset.post("/api/dev/clock", json={"action": "reset"})
        except Exception:  # noqa: BLE001
            print("警告：無法重設 dev 時鐘，請手動按「重設為真實時間」", file=sys.stderr)
        await reset.aclose()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default="http://localhost:8000")
    ap.add_argument("--users", type=int, default=300)
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    why = guard(args.base_url)
    if why:
        print(f"拒絕執行：{why}", file=sys.stderr)
        return 2
    if args.users < 1 or args.users > 1000:
        print("--users 須介於 1 到 1000", file=sys.stderr)
        return 2
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
