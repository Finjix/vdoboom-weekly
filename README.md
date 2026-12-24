# vdoboom-weekly

为《无尽冬日》寻找 AI 真人广告参考。Playwright 从 ADXRay 国内游戏版采集候选，Agent 看画面、听声音、写三个原创剧情方案。用户选定后，Agent 直接使用现有的 [video-boomer](../video-boomer) 制作剧情 A 面。

## 在 Codex 里使用

从本仓库打开对话，Agent 按 [AGENTS.md](AGENTS.md) 工作。可以直接发送下面这句话。

> 搜近 90 天全游戏素材，给我三个新方案，做一条。角色用 D:\finjix\素材\AI剧情角色。

Agent 会直接发来参考原片和三个方案的文字。每案按秒对照原片，写清演员怎么接话、镜头怎么转移注意、哪里停乐、包袱怎么落，以及《无尽冬日》怎么出现在剧情里。回复编号和修改意见后才开始生成。按需启动，不会在后台定时花费生成额度。

## 改编目标

尽量保留观众看原片时的感受，人物动机、情节因果、对白和结局重新创作。例如原片的笑点靠两人同框，一人说话时另一人已经偷偷改了主意，就把听者的小动作和接话时机一起写进镜头。切成轮流说话的两个大头，观众就看不到这个包袱了。

植入也要拆解。看原片把游戏名、卖点和角色反应放在哪一拍，用《无尽冬日》里真实的经营选择、资源或设施带出后果。保留适合的植入方式和喜剧分寸，游戏名、台词、道具、玩法反馈按本品重写。只交付剧情 A 面。详细做法见 [逐拍拆解与复核](AGENTS.md#从原片到新片)。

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
python -m weekly scan --out $batch --keyword '剧情' --tag 写实
python -m weekly scan --out $batch --keyword 'AI短剧' --sort '出现次数'
python -m weekly fetch --out $batch 12 36 57
```

- `scan` 按北京时间取包含当天的连续 90 天，同时勾选“新增素材”。默认按“最多计划使用”排序。可加 `--tag 真人` 或 `--tag 写实` 补搜。参考片只看是否为写实真人风格的 AI 剧情短剧或故事，不限游戏，包括《无尽冬日》。看 `search-*.jpg` 按编号选择，`queries.json` 记每次查询，`catalog.json` 记去重后的卡片。站点匹配总数和本批实际查看数量是两回事。
- `fetch` 按原查询重开页面，以封面、产品和时长匹配，避免排名变化导致错取。榜单变动太大时重新扫描对应关键词并适当增加页数。只取选中参考的播放器视频，详情页首投超出窗口时剔除。每条成功后即保存，可重跑续取。
- `videos/` 包含参考 MP4 和标秒预览。`sources.json` 保存详情页、投放周期、累计天数、关联计划数、编码与重复线索。历史来自同级批次的 `sources.json`，同一个候选不重复下载。相同内容标记 `duplicate`，相似开场标记 `similar`，仍应靠 Agent 对照画面识别剪辑变体。

## 方案文字

Agent 看完画面和原声后在批次目录写 `concepts.json`，按推荐顺序排列。下方为一项的格式示例，原片信息和时点仅供示意。每次按实片填写，避免套用示例或把某种演法固定给所有广告。用 `python -m weekly proposals --out $batch` 校验并输出各方案文字，末尾列出要发送的参考视频。命令不写文件，无需登录，不调用生成服务。Agent 把列出的原片发给用户，再贴出每案文字，不另做网页。

```json
[
  {
    "ref": "012", "title": "烤火摊倒闭了？", "kind": "双人喜剧", "len": 18,
    "line": "烤火，一块煤一位！", "one": "领主把大熔炉升了级，卖暖座的铁匠当场换了门生意。",
    "cast": "01 铁匠、03 领主", "why": "同框看他变脸，最后一个动作又能接回开价。", "risk": "铁匠看向外套的眼神要先于开价。",
    "start": 5, "time": 23,
    "proof": "片头有 AI 标识", "curve": "对手拆台，摊主愣半拍，随即用开场的语气重新开价。",
    "delta": "保留一本正经讨价还价的演法，改为供暖改善后暖座无人要，铁匠转行收外套。摆摊是喜剧演绎。",
    "experience": {
      "acting": "原片一人越说越快，另一人不动声色。铁匠伸手要煤，领主只挑眉，抢在铁匠收手前接话。",
      "rhythm": "18 秒，开头连续两轮短答，中段留半秒给变脸，最后三秒回到开场吆喝。",
      "camera": "保留双人平视中景，用手势把视线从摊位带向大熔炉，最后切回原机位。",
      "comedy": "跟原片一样让观众先懂，铁匠慢一拍才反应过来。最后重复开价，卖的东西变了。",
      "placement": "原片在生意翻转时由摊主点名。新片让铁匠对镜头抱怨，带出《无尽冬日》和大熔炉升级。",
      "beats": [
        {"src": 5, "at": 0, "name": "开价", "watch": "摊主拍桌，对手伸手抢话。", "play": "铁匠拍凳子吆喝，领主推开他的手。两人同框。"},
        {"src": 10, "at": 5, "name": "拆台", "watch": "手势引出新信息，音乐骤停。", "play": "领主往身后一指，大熔炉火光升起。排队的人纷纷脱外套。铁匠伸着手愣半秒。"},
        {"src": 15, "at": 10, "name": "改口", "brand": true, "watch": "摊主转向观众，顺嘴带出游戏名。", "play": "铁匠压低声音冲镜头问，‘你们玩《无尽冬日》，大熔炉都升这么快啊？’眼睛已在瞟外套。"},
        {"src": 20, "at": 15, "name": "再开价", "watch": "回到开场构图，用相同腔调落包袱。", "play": "铁匠拍了拍空凳，接过外套。‘存袄！一块煤一件！’领主立刻把外套抢回去。"}
      ]
    },
    "cue": "拍凳声卡第一拍，指向炉子时停乐，最后一声吆喝前接回鼓点。",
    "track": "待核实", "song_url": "", "credit": "选案后核对曲名、版本和使用条件。"
  }
]
```

- `ref` 是本批素材编号。`start` 和 `time` 是所选剧情在完整参考片中的起止秒，保留剧情内的植入和收尾。投放指标、详情链接和本地视频按编号读取。有 `复核记录.md` 时在文末列出路径。
- `beats[].src` 是原片绝对秒数，落在所选片段内。`at` 是新片**导出后**的目标秒数，从 0 递增到 `len` 之前。上例从原片第 5 秒起看，新片从第 0 秒起演。一个节拍对应一次信息、动作或情绪变化，可以在同一镜头内连续发生。
- `watch` 写原片中看得见、听得见的依据，`play` 写新片动作、对白或镜头处理。至少一拍用 `"brand": true` 标记真实植入，具体到谁说什么、观众看见什么。无明显笑点的原片在 `comedy` 写原有情绪和反应时机。
- 旧版 `story` 和 `stops` 仍可输出文字。旧案接着制作时由 Agent 回看原片补齐 `experience`。改版前保留旧选案数据。

## 直接使用 video-boomer

以下命令在现有仓库执行。研究项目只做本地分析，不需要提交生成。可将多个项目名一起传给 `listen`，复用同一套本地识别模型。

```powershell
Set-Location -LiteralPath 'D:\project\video-boomer'
$env:VIDEO_BOOMER_DATA = Join-Path $batch '样片拆解'
python -m boomer.drama new ref012 --direction '仅分析参考片' --sample-video "$batch\videos\012.mp4"
python -m boomer.drama analyze ref012
python -m boomer.drama listen ref012 --sample
```

用户明确选案后，在本仓库按**方案序号**导出该案的 `direction.md`，将用户修改合入提纲。命令只整理本地文本。若已有内容不同的方向文件，会另存 `direction-01.draft.md` 等草稿，保留原文件。下例假设用户选了第 1 案，主参考编号是 012，现有方向稿已合并。

```powershell
Set-Location -LiteralPath 'D:\project\vdoboom-weekly'
python -m weekly direction --out $batch 1

# 核对提纲和用户意见后，直接在原仓库新建成片项目
Set-Location -LiteralPath 'D:\project\video-boomer'
$env:VIDEO_BOOMER_DATA = Join-Path $batch '制作'
python -m boomer.drama new film01 --direction "$batch\direction.md" --sample-video "$batch\videos\012.mp4" --assets 'D:\finjix\素材\AI剧情角色' --aspect 9:16
```

`--sample-video` 把原片关联到本地项目供分析。实际拍摄用用户定妆照和新场景图片。Agent 按原项目的 `docs/drama-playbook.md` 和 `docs/drama-script-spec.md` 把提纲写入分镜和剪辑。若导出速度为 1.2 倍，成片 2 秒动作在原素材中约需 2.4 秒，还要考虑裁切和单镜调速。以 `groups`、剪辑表、成片和原声复看为准。一条成片可能分多组生成，服务端失败后重新提交可能再次计费。

交付前对照原片复看，核实是否真的演出了相同的节奏与情绪、游戏名能否听清或读清、玩法是否影响结果。制作记录按下表写实际观察，偏差明显时先调整剪辑，再决定是否补拍。

| 关键节点 | 原片秒 | 新片目标秒 | 导出实测秒 | 观众能看到或听到什么 | 差异与处理 |
|---|---|---|---|---|---|
| 示例 · 改口 | 15 | 10 | 10.3 | 铁匠转向镜头说出游戏名 | 迟了 0.3 秒，保留停顿让变脸更清楚 |

## 回归检查

在本仓库执行 `python -m unittest discover -v`。使用本地合成视频与模拟数据，不登录网站，不请求生成服务。真实采集可以先只扫一页，再取一个编号验证详情日期、声音、播放和重复执行。
