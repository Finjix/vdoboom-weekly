"""Share the same source cues and performance notes between proposals and production."""
from math import isfinite
from pathlib import Path
from urllib.parse import urlsplit

from .catalog import read


NOTES = {"acting": "表演与接话", "rhythm": "整体节奏", "camera": "镜头语言",
         "comedy": "笑点与情绪", "placement": "《无尽冬日》植入"}


def _seconds(value):
    return type(value) in (int, float) and isfinite(value)


def _timeline(plan, n):
    """Source times are absolute. Target times refer to the final cut after retiming."""
    exp = plan["experience"]
    if not isinstance(exp, dict):
        raise ValueError(f"方案 {n} 的 experience 应为对象")
    missing = [label for key, label in NOTES.items() if not isinstance(exp.get(key), str) or not exp[key].strip()]
    if missing:
        raise ValueError(f"方案 {n} 缺少{'、'.join(missing)}")
    beats = exp.get("beats")
    if not isinstance(beats, list) or not beats:
        raise ValueError(f"方案 {n} 缺少原片与新片的节拍对照")
    start = plan.get("start", 0)
    previous = -1
    for i, beat in enumerate(beats, 1):
        where = f"方案 {n} 第 {i} 拍"
        if not isinstance(beat, dict) or not all(isinstance(beat.get(k), str) and beat[k].strip()
                                                 for k in ("name", "watch", "play")):
            raise ValueError(f"{where} 需写明名称、原片观察和新片拍法")
        src, at = beat.get("src"), beat.get("at")
        if not _seconds(src) or not start <= src < plan["time"]:
            raise ValueError(f"{where} 的原片时间不在片段内")
        if not _seconds(at) or not previous < at < plan["len"] or (i == 1 and at != 0):
            raise ValueError(f"{where} 的新片时间应从 0 秒开始，逐拍递增且小于片长")
        previous = at
    if not any(b.get("brand") is True for b in beats):
        raise ValueError(f"方案 {n} 请用 brand 标记《无尽冬日》植入所在的节拍")
    plan["stops"] = [[b["src"], b["name"]] for b in beats]


def _load(out, choice=None):
    plans = read(out / "concepts.json", [])
    sources = {s["no"]: s for s in read(out / "sources.json", [])}
    cards = read(out / "catalog.json", [])
    if not plans or not cards:
        raise ValueError("请先采集素材并写入 concepts.json")
    if choice is not None and not 1 <= choice <= len(plans):
        raise ValueError(f"请选择方案 1 至 {len(plans)}")
    for n, plan in enumerate(plans, 1):
        if choice is not None and n != choice:
            continue
        required = ("ref", "title", "kind", "len", "line", "one", "why", "cast", "risk",
                    "time", "proof", "curve", "delta", "cue")
        if "experience" not in plan:
            if choice is not None:
                raise ValueError(f"方案 {n} 请先回看原片，补齐 experience 和节拍后再导出")
            required += ("story", "stops")  # Archived proposals can still be viewed.
        missing = [key for key in required if not plan.get(key)]
        if missing:
            raise ValueError(f"方案 {n} 缺少 {', '.join(missing)}")
        source = sources.get(int(plan["ref"]))
        if not source:
            raise ValueError(f"方案 {n} 未找到已下载的参考编号 {plan['ref']}")
        f = Path("videos") / f"{source['no']:03}.mp4"
        if not (out / f).is_file() or not (out / f.with_suffix(".jpg")).is_file():
            raise ValueError(f"缺少原片或分镜，请重新 fetch {source['no']}")
        url = urlsplit(source["url"])
        if url.scheme != "https" or url.hostname != "adxray.dataeye.com":
            raise ValueError(f"方案 {n} 的 ADXRay 来源链接异常")
        start = plan.get("start", 0)
        end = plan["time"]
        if not _seconds(start) or not _seconds(end) or not 0 <= start < end <= source["seconds"] + 0.05:
            raise ValueError(f"方案 {n} 的片段范围超出参考时长")
        if not _seconds(plan["len"]) or plan["len"] <= 0:
            raise ValueError(f"方案 {n} 的预计时长应为正数")
        if "experience" in plan:
            _timeline(plan, n)
        elif any(not start <= t < end for t, _ in plan["stops"]):
            raise ValueError(f"方案 {n} 的跳转秒数不在片段内")
        plan.update(n=n, source=source["product"], file=f.as_posix(), url=source["url"],
                    first=source["first"], active_days=source["active_days"], plan_count=source["plan_count"],
                    clip=f"{start:g}–{end:g} 秒")
    return plans, cards, sources


def direction(out, choice):
    """Export just the chosen proposal. Keep hand-edited direction.md intact."""
    plans, _, _ = _load(out, choice)
    p = plans[choice - 1]
    exp = p["experience"]
    lines = [
        f"# 《无尽冬日》真人剧情 A 面 · {p['title']}", "",
        f"选案 {choice:02} · 预计 {p['len']:g} 秒 · {p['kind']}", "",
        f"{p['one']}　{p['line']}", "", f"角色图　{p['cast']}", "",
        f"主参考　[{p['source']} · {p['ref']}]({p['url']})　{p['file']}　{p['clip']}",
        "样片和原片观察仅供分析。用新人物目标、行动、对白和结果实现相近的观看体验。", "",
        f"原片　{p['curve']}", "", f"改编　{p['delta']}", "",
        "## 导演提示", "",
        *[f"- **{label}**　{exp[key]}" for key, label in NOTES.items()],
        f"- **声音与停顿**　{p['cue']}",
        f"- **配乐参考**　{p.get('track') or '待核实'}　{p.get('song_url') or ''}　{p.get('credit') or ''}",
        f"- **拍摄重点**　{p['risk']}", "",
        "## 分镜依据", "",
        "新片时间按导出成片计。原片秒数从素材开头计。一拍可以跨镜，同一长镜也可包含多拍。", "",
    ]
    lines += _beats(p)
    target = out / "direction.md"
    content = "\n".join(lines)
    if target.exists() and target.read_text(encoding="utf-8") != content:
        target = out / f"direction-{choice:02}.draft.md"
    target.write_text(content, encoding="utf-8")
    return target


def _beats(plan, level="###"):
    lines = []
    for b in plan["experience"]["beats"]:
        marker = " · 植入" if b.get("brand") is True else ""
        lines.extend([f"{level} 新片 {b['at']:g} 秒 · {b['name']}{marker}", "",
                      f"原片 {b['src']:g} 秒　{b['watch']}", "", f"新片　{b['play']}", ""])
    return lines


def proposals(out):
    """Return every proposal as text plus the local reference videos to send with it. Writes nothing."""
    plans, cards, sources = _load(out)
    period = " — ".join(cards[-1]["window"])
    count = len({c["product"] for c in cards})
    lines = [f"# 《无尽冬日》选案 · {period}", "",
             f"{count} 款游戏　/　{len(cards)} 条去重候选　/　{len(sources)} 条原片", ""]
    for p in plans:
        lines += [
            f"## 方案 {p['n']} · {p['title']}", "",
            f"{p['kind']} · 预计 {p['len']:g} 秒 · 角色　{p['cast']}", "",
            f"{p['one']}　{p['line']}", "",
            f"主参考　{p['source']} · {p['ref']} · {p['clip']}　{(out / p['file']).as_posix()}",
            f"首投 {p['first']} · 投放 {p['active_days']} 天 · 关联计划 {p['plan_count']}　{p['url']}",
            f"AI 依据　{p['proof']}", "",
            f"原片　{p['curve']}", "", f"改编　{p['delta']}", "",
            f"值得保留　{p['why']}", "", f"难拍之处　{p['risk']}", "",
        ]
        if "experience" in p:
            exp = p["experience"]
            lines += [f"- **{label}**　{exp[key]}" for key, label in NOTES.items()]
            lines += [f"- **声音与停顿**　{p['cue']}", f"- **配乐参考**　{p.get('track') or '待核实'}", ""]
            lines += _beats(p, "####")
        else:  # Archived proposals keep their old story table.
            lines += [f"- {' · '.join(map(str, row))}" for row in p["story"]]
            lines += [f"- 原片 {t:g} 秒 · {name}" for t, name in p["stops"]]
            lines += [f"- **声音与停顿**　{p['cue']}", ""]
    files = dict.fromkeys((out / p["file"]).as_posix() for p in plans)
    lines += ["## 发送的参考视频", "", *[f"- {f}" for f in files]]
    if (out / "复核记录.md").is_file():
        lines += ["", f"复核记录　{(out / '复核记录.md').as_posix()}"]
    return "\n".join(lines)
