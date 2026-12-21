# vdoboom-weekly

为《无尽冬日》寻找 AI 真人广告参考。Playwright 从 ADXRay 国内游戏版采集候选，Agent 看画面、听声音、写三个原创剧情方案。用户选定后，Agent 直接使用现有的 [video-boomer](../video-boomer) 制作剧情 A 面。

## 在 Codex 里使用

从本仓库打开对话，Agent 按 [AGENTS.md](AGENTS.md) 工作。可以直接发送下面这句话。

> 搜近 90 天全游戏素材，给我三个新方案，做一条。角色用 D:\finjix\素材\AI剧情角色。

Agent 会展示带参考、差异和拍摄建议的选案。回复编号和修改意见后才开始生成。按需启动，不会在后台定时花费生成额度。

## 环境与登录

Windows、Python 3.11+、Microsoft Edge、FFmpeg 和 FFprobe。使用具备采集权限的 ADXRay 账号。首次登录或失效时在独立浏览器窗口中完成验证。

```powershell
python -m pip install -r requirements.txt
python -m weekly login
```

默认使用 Edge。使用本机 Chrome 可在当前终端设置 `$env:WEEKLY_CHANNEL = 'chrome'`。只有登录命令显示窗口，扫描和取片使用无头模式。登录状态仅保存在当前 Windows 用户的 `~\.vdoboom-weekly\browser-state.json`，具有会话访问权限，不要分享或提交。不要把样片、私有素材或个人配置放进 Git。

## 手动检查采集

每个批次使用独立的同级目录，扫描和取片使用同一目录。以下为命令示例，编号要换成本次预览上的实际编号。

```powershell
$batch = Join-Path 'D:\每周视频量产\vdoboom-weekly' (Get-Date -Format 'yyyyMMdd-HHmmss')
python -m weekly scan --out $batch --pages 2
python -m weekly scan --out $batch --keyword '疯狂水世界'
python -m weekly scan --out $batch --keyword 'AI短剧' --sort '出现次数'
python -m weekly fetch --out $batch 12 36 57
```

- `scan` 按北京时间取包含当天的连续 90 天，同时勾选“新增素材”。默认按“最多计划使用”排序。可加 `--tag 真人` 或 `--tag 写实` 补搜。看 `search-*.jpg` 按编号选择，`queries.json` 记每次查询，`catalog.json` 记去重后的卡片。站点匹配总数和本批实际查看数量是两回事。
- `fetch` 按原查询重开页面，以封面、产品和时长匹配，避免排名变化导致错取。榜单变动太大时重新扫描对应关键词并适当增加页数。只取选中参考的播放器视频，详情页首投超出窗口时剔除。每条成功后即保存，可重跑续取。
- `videos/` 包含参考 MP4 和标秒预览。`sources.json` 保存详情页、投放周期、累计天数、关联计划数、编码与重复线索。历史来自同级批次的 `sources.json`，同一个候选不重复下载。相同内容标记 `duplicate`，相似开场标记 `similar`，仍应靠 Agent 对照画面识别剪辑变体。

## 本地选案页

Agent 阅读样片后在批次目录写 `concepts.json`，按推荐顺序排列。下方是一项的格式示例，编号、时长和观察结论要随当轮实片更换。用 `python -m weekly preview --out $batch` 生成可离线播放的 `选案.html`。这个命令无需登录，不调用生成服务。

```json
[
  {
    "ref": "012", "title": "谁把钟敲早了？", "kind": "避险", "len": 25,
    "line": "还没下工，谁敲的钟？", "one": "守夜人提前敲钟，把工人从塌方前的矿道里喊出来。",
    "story": [["00–03", "误报", "工头按住钟锤。"], ["03–18", "回声", "守夜人让大家听矿道里的碎石声，带头撤离。"], ["18–25", "揭晓", "最后一人越过警戒线，入口被雪封住。"]],
    "cast": "01 工头、03 守夜人", "why": "先听见危险，再看见它。", "risk": "声音要先于画面。",
    "start": 0, "time": 12, "stops": [[0, "开场"], [7.5, "转折"]], "frame": 3,
    "proof": "片头有 AI 标识", "curve": "用第二次响声改变观众判断。",
    "delta": "只借声音误导，人物动机和集体撤离的结局另写。", "cue": "钟声响时停乐。",
    "track": "待核实", "song_url": "", "credit": "选案后核对曲名、版本和使用条件。"
  }
]
```

`start` 和 `time` 是参考片的起止秒，`stops` 也按参考片原时间标注。`len` 是新剧情的预计时长。`frame` 可选，对应下文样片项目中已有的分析帧编号。投放指标、详情链接和视频路径按 `ref` 从本批获取。有 `复核记录.md` 时会自动链接。改版前保留旧选案数据和页面。

## 直接使用 video-boomer

以下命令在现有仓库执行。研究项目只做本地分析，不需要提交生成。可将多个项目名一起传给 `listen`，复用同一套本地识别模型。

```powershell
Set-Location -LiteralPath 'D:\project\video-boomer'
$env:VIDEO_BOOMER_DATA = Join-Path $batch '样片拆解'
python -m boomer.drama new ref012 --direction '仅分析参考片' --sample-video "$batch\videos\012.mp4"
python -m boomer.drama analyze ref012
python -m boomer.drama listen ref012 --sample
```

用户明确选案后，Agent 另建成片项目。将选定的方向交给原工作流，按原项目的 `docs/drama-playbook.md` 和 `docs/drama-script-spec.md` 创作分镜及准备配乐。样片仅供研究，拍摄使用用户角色和新场景。

```powershell
$env:VIDEO_BOOMER_DATA = Join-Path $batch '制作'
python -m boomer.drama new film01 --direction "$batch\direction.md" --assets 'D:\finjix\素材\AI剧情角色' --aspect 16:9
```

生成与质检继续遵循原仓库的剧情视频工作流。一条成片可能分多组生成，服务端失败后重新提交可能再次计费。

## 回归检查

在本仓库执行 `python -m unittest discover -v`。使用本地合成视频与模拟数据，不登录网站，不请求生成服务。真实采集可以先只扫一页，再取一个编号验证详情日期、声音、播放和重复执行。
