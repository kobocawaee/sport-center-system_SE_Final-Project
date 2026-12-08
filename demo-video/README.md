# Demo 影片製作（依 `sports-center/docs/demo/demo-video-storyboard.md`）

成品：`out/sports-center-demo.mp4`（1920×1080、30fps、約 5:35，中文旁白＋燒錄字幕）
附檔：`out/youtube-chapters.txt`（YouTube 說明欄章節）、`out/subtitles.srt`（字幕稿；字幕已燒進畫面，上傳時不必再加）

## 做法

- 畫面：Playwright 以 1280×720、裝置縮放 1.5（＝150% 縮放、實際 1920×1080）操作真實系統，CDP screencast 擷取影格；模擬游標、點擊漣漪、紅框標示都是錄影時注入頁面。
- 旁白：edge-tts `zh-TW-HsiaoChenNeural` 合成；每段畫面配一句，畫面比旁白短就停在最後一格。
- 資料：獨立資料庫 `sports_video`（不碰 `sports_dev`／`sports_test`），流程 A → B → C → 管理端依序跑，中間不重設，儀表板才有數字。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `rec.py` | 錄影共用工具（Recorder、Actor、時間控制面板 Panel） |
| `seg_a.py` / `seg_b.py` / `seg_c.py` / `seg_d.py` | 片頭＋流程 A、流程 B、流程 C、管理端的自動操作腳本 |
| `edl.py` | 剪輯清單：每個鏡頭的畫面區段、旁白、角色標籤、字卡；**片頭組別、組員改 `TEAM`** |
| `build.py` | 產生旁白、字幕、疊圖並輸出影片 |
| `reset.sh` / `snap.sh` | 重建 `sports_video`、存取快照（`after_a`、`after_b`、`c_seeded`、`after_c`） |

## 只改文字（旁白、字卡、片頭）

改 `edl.py` 後執行（不用重錄）：

```powershell
python build.py
```

## 重錄

```powershell
cd ..\sports-center
docker compose up -d db
docker compose exec db psql -U sports -d postgres -c "CREATE DATABASE sports_video;"   # 已存在可略過
$env:DATABASE_URL = "postgresql+psycopg://sports:sports_dev_pw@db:5432/sports_video"; $env:APP_ENV = "demo"; $env:ENABLE_DEV_TOOLS = "true"
docker compose up -d api web
cd ..\demo-video
bash reset.sh; python seg_a.py; bash snap.sh save after_a
python seg_b.py; bash snap.sh save after_b
# seg_c 前要先把時鐘設 11/05 10:00 並跑 seed-flow-c（見 seg_c.py 開頭說明），存成 c_seeded
python seg_c.py; python seg_d.py
python build.py
```

錄完照 flow-a.md「展示完還原」：重設時鐘、清掉三個環境變數後 `docker compose up -d api`。

不需要時可刪除錄影用資料庫：`DROP DATABASE sports_video; DROP DATABASE snap_after_a;`（另有 `snap_after_b`、`snap_c_seeded`、`snap_after_c`）。
