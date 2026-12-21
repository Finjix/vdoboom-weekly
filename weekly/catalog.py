"""Keep batch IDs stable while the site's rankings change."""
from datetime import datetime
from itertools import groupby
import json

from playwright.sync_api import Error

from . import adx, media


def read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def scan(p, out, keyword="", sort=adx.SORTS[0], tag="", pages=1):
    out.mkdir(parents=True, exist_ok=True)
    covers = out / "covers"
    covers.mkdir(exist_ok=True)
    catalog = out / "catalog.json"
    rows = read(catalog, [])
    queries = read(out / "queries.json", [])
    known = {x["key"]: x for x in rows}
    query = dict(keyword=keyword, sort=sort, tag=tag)
    adx.search(p, **query)
    print(f"近90天新增视频 {keyword or '全游戏'} {tag} {sort}", flush=True)
    for page_no in range(1, pages + 1):
        if page_no > 1 and not adx.next_page(p):
            break
        found = adx.read_cards(p, covers)
        total = adx.checked_filters(p.locator("body").inner_text(), sort, tag)
        entries = []
        before = len(rows)
        for i, data in found:
            key = data["key"]
            if key not in known:
                item = dict(no=len(rows) + 1, **data, query=query, page=page_no,
                            rank=i + 1, window=adx.period())
                rows.append(item)
                known[key] = item
            item = known[key]
            label = f"{item['no']:03} {item['product'][:10]} {item['duration']} {item['plans']}计划"
            entries.append((covers / (key + ".jpg"), label))
        sheet = f"search-{len(queries)+1:02}.jpg"
        if entries:
            media.grid(entries, out / sheet, 5, (302, 166))
        queries.append(dict(query=query, total=total, page=page_no, window=adx.period(),
                            when=datetime.now(adx.CN).isoformat(timespec="seconds"),
                            returned=len(found), added=len(rows)-before, sheet=sheet if entries else None))
        write(catalog, rows)
        write(out / "queries.json", queries)
        print(f"第 {page_no} 页采集 {len(found)}，去重后新增 {len(rows)-before}，累计 {len(rows)}。{sheet}", flush=True)


def prior_sources(out):
    for path in out.parent.glob("*/sources.json"):
        if path.parent != out and (path.parent / "catalog.json").is_file():
            yield from read(path, [])


def accept(out, item, detail, tmp):
    """Validate before publishing the file or adding it to the reference list."""
    sources = read(out / "sources.json", [])
    number = item["no"]
    target = out / "videos" / f"{number:03}.mp4"
    target.parent.mkdir(exist_ok=True)
    info = media.inspect_video(tmp)
    span = 0
    for part in item["duration"].split(":"):
        span = 60 * span + int(part)
    if abs(span - info["seconds"]) > 2:
        raise ValueError("播放器时长与卡片不符")
    hashes = media.storyboard(tmp, target.with_suffix(".jpg"), audio=bool(info["audio"]))
    row = {**item, **detail, **info, "frames": hashes, "file": target.relative_to(out).as_posix()}
    for prev in [s for s in sources if s["no"] != number] + list(prior_sources(out)):
        if prev["sha256"] == info["sha256"] or prev["url"] == detail["url"]:
            row["duplicate"] = prev["url"]
            break
        if media.similar(hashes, prev.get("frames", [])):
            row["similar"] = prev["url"]
    tmp.replace(target)
    write(out / "sources.json", [x for x in sources if x["no"] != number] + [row])
    flag = "重复" if "duplicate" in row else "疑似同开头" if "similar" in row else ""
    print(f"{number:03} {item['product']} {detail['first']} {info['seconds']}s 音轨 {info['audio']} {flag}", flush=True)


def pending(out, numbers):
    """Check the actual local files before using the logged-in browser."""
    wanted = set(numbers)
    for row in read(out / "sources.json", []):
        number = row["no"]
        if number not in wanted:
            continue
        path = out / row["file"]
        if path.is_file() and media.digest(path) == row["sha256"] and path.with_suffix(".jpg").is_file():
            print(f"{number:03} 已有原片和分镜，校验通过")
            wanted.remove(number)
    catalog = {x["no"]: x for x in read(out / "catalog.json", [])}
    if wanted - catalog.keys():
        raise ValueError(f"未知编号：{sorted(wanted - catalog.keys())}")
    history = {x["key"] for x in prior_sources(out)}
    rows = []
    for n in sorted(wanted):
        if catalog[n]["key"] in history:
            print(f"{n:03} 历史已采集，跳过，请换一条")
        else:
            rows.append(catalog[n])
    return rows


def fetch(p, out, rows):
    errors = []

    def group(row):
        return (row["query"]["keyword"], row["query"]["sort"], row["query"]["tag"])

    for j, (_, batch) in enumerate(groupby(sorted(rows, key=group), group)):
        batch = list(batch)
        if j:
            p.reload(wait_until="domcontentloaded")
        adx.search(p, **batch[0]["query"])
        remaining = {r["key"]: r for r in batch}
        for i in range(1, max(r["page"] for r in batch) + 1):
            if i > 1 and not adx.next_page(p):
                break
            for index, current in adx.read_cards(p):
                item = remaining.pop(current["key"], None)
                if not item:
                    continue
                n = item["no"]
                tmp = out / f"{n:03}.part"
                try:
                    detail = adx.read_video(p, index, item, tmp)
                    accept(out, item, detail, tmp)
                except (Error, ValueError) as exc:
                    # Playwright call logs can contain temporary signed links.
                    errors.append(f"{n:03} " + (str(exc) if isinstance(exc, ValueError) else "打开详情或获取素材失败"))
                finally:
                    tmp.unlink(missing_ok=True)
            if not remaining:
                break
        errors.extend(f"{r['no']:03} 榜单中未匹配到同一封面、产品和时长，请重新搜索" for r in remaining.values())
    if errors:
        raise RuntimeError("\n".join(errors))
