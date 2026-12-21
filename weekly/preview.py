"""Render the agent's proposals with measured metadata and local playback."""
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit

from .catalog import read


def render(out):
    plans = read(out / "concepts.json", [])
    sources = {s["no"]: s for s in read(out / "sources.json", [])}
    cards = read(out / "catalog.json", [])
    if not plans or not cards:
        raise ValueError("请先采集素材并写入 concepts.json")
    for n, plan in enumerate(plans, 1):
        required = ("ref", "title", "kind", "len", "line", "one", "story", "why", "cast", "risk",
                    "time", "proof", "curve", "delta", "cue", "stops")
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
        if not 0 <= start < end <= source["seconds"] + 0.05:
            raise ValueError(f"方案 {n} 的片段范围超出参考时长")
        if any(not start <= t < end for t, _ in plan["stops"]):
            raise ValueError(f"方案 {n} 的跳转秒数不在片段内")
        plan.update(n=n, source=source["product"], file=f.as_posix(), url=source["url"],
                    first=source["first"], active_days=source["active_days"], plan_count=source["plan_count"],
                    clip=f"{start:g}–{end:g} 秒")
        # Use only an existing local still. A browser should not fetch remote posters.
        poster = plan.get("poster", "")
        if not poster and "frame" in plan:
            poster = f"样片拆解/ref{source['no']:03}/analysis/sample_frames/f_{plan['frame']:04}.jpg"
        if (not poster or ":" in poster or Path(poster).anchor
                or not (out / poster).resolve().is_relative_to(out.resolve()) or not (out / poster).is_file()):
            poster = ""
        plan["poster"] = poster
    template = Path(__file__).with_name("selection.html").read_text(encoding="utf-8")
    period = " — ".join(cards[-1]["window"])
    count = len({c["product"] for c in cards})
    stats = f"{count} 款游戏　/　{len(cards)} 条去重候选　/　{len(sources)} 条原片"
    notes = '<a href="复核记录.md">复核记录</a>' if (out / "复核记录.md").is_file() else ""
    data = json.dumps(plans, ensure_ascii=False).replace("<", r"\u003c")
    html = (template.replace("__PERIOD__", escape(period)).replace("__STATS__", stats)
            .replace("__NOTES__", notes).replace("__PLANS__", data))
    target = out / "选案.html"
    target.write_text(html, encoding="utf-8")
    return target
