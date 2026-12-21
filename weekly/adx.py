"""Read the filters, cards and player actually displayed on ADXRay domestic games."""
from datetime import datetime, timedelta, timezone
import hashlib
from io import BytesIO
import re
from urllib.parse import urlsplit

from PIL import Image
from playwright.sync_api import TimeoutError as BrowserTimeout

from .browser import dataeye

SORTS = ("最多计划使用", "出现次数", "素材使用天数", "最近出现", "最多点赞", "最多播放")
CN = timezone(timedelta(hours=8))
DATE = r"\d{4}-\d{2}-\d{2}"


def period(end=None):
    end = end or datetime.now(CN).date()
    return [(end - timedelta(days=89)).isoformat(), end.isoformat()]


def cards(p):
    return p.locator(".ant-col").filter(has_text="关联计划数")


def settle(p):
    # Some filters redraw the entire search form. Don't click through the redraw.
    p.mouse.move(8, 8)
    p.wait_for_timeout(650)
    p.wait_for_function("""() => {
        const s = document.body.innerText
        return s.includes('没有找到符合条件的素材') || (s.includes('共找到') &&
            s.includes('关联计划数') && !document.querySelector('.ant-spin-spinning'))
    }""", timeout=20000)
    p.wait_for_timeout(1100)


def checked_filters(text, sort, tag):
    summary = re.sub(r"\s+", "", text.split("清除所选")[0])
    required = ["素材类型：视频", "排序方式：" + sort]
    if tag:
        required.append("创意标签：" + tag)
    missing = [t for t in required if t not in summary]
    if missing:
        raise ValueError(f"筛选未生效：{missing}")
    match = re.search(rf"日期范围：.*?({DATE})\s*-\s*({DATE})\s*共找到\s*(\S+)\s*组素材", text, re.S)
    if not match or list(match.groups()[:2]) != period():
        raise ValueError("页面日期与北京时间近 90 天不符，未采集")
    return match[3]


def search(p, keyword="", sort=SORTS[0], tag=""):
    p.set_default_timeout(12000)
    p.locator("input[type=password], input[placeholder=关键词]").first.wait_for(state="visible", timeout=25000)
    if p.locator("input[type=password]").first.is_visible():
        raise RuntimeError("请先运行 python -m weekly login 完成 ADXRay 登录。")
    settle(p)

    def select(label, active):
        for _ in range(2):
            if active in p.locator("body").inner_text().split("媒体平台：")[0] or (
                    label == "90天" and active in p.locator("body").inner_text().split("共找到")[0]):
                return
            trigger = p.get_by_text(label, exact=True).first
            trigger.wait_for()
            trigger.evaluate("el=>el.click()")
            settle(p)

    select("视频", "素材类型：视频")
    select("90天", period()[0])
    if tag:
        p.get_by_text("展开", exact=True).nth(3).click()
        select(tag, "创意标签：" + tag)
    select(sort, "排序方式：" + sort)
    new = p.locator("label").filter(has_text="新增素材")
    if not new.locator("input").is_checked():
        new.get_by_text("新增素材", exact=True).first.click()
        settle(p)
    field = p.get_by_placeholder("关键词", exact=True)
    if keyword:
        field.fill(keyword)
        field.press("Enter")
        settle(p)
        p.wait_for_timeout(800)
    if not new.locator("input").is_checked() or field.input_value() != keyword:
        raise ValueError("新增素材筛选或关键词未生效")
    return checked_filters(p.locator("body").inner_text(), sort, tag)


def next_page(p):
    last = p.get_by_text(re.compile(r"^共\d+页$")).last
    if not last.count():
        return False
    button = last.locator("..").locator("li").filter(has=p.locator('[aria-label*="right"]')).last
    if not button.count():
        return False
    previous = cards(p).first.inner_text()
    button.click()
    settle(p)
    return cards(p).count() > 0 and cards(p).first.inner_text() != previous


def card_key(row):
    # Identical artwork sometimes appears with different video lengths.
    raw = "|".join(row[k] for k in ("product", "cover", "duration"))
    return hashlib.sha256(raw.encode()).hexdigest()[:20]


def read_cards(p, covers=None):
    """Scroll lazy-loaded rows into view and crop only the card art for triage."""
    items = cards(p)
    n = items.count()
    rows = []
    for start in range(0, n, 4):
        items.nth(start).evaluate("el=>el.scrollIntoView({block:'center'})")
        p.wait_for_timeout(200)
        try:
            p.wait_for_function("""start => {
                const es = Array.from(document.querySelectorAll('.ant-col'))
                    .filter(e=>e.innerText.includes('关联计划数')).slice(start,start+4)
                return es.every(e=>Array.from(e.querySelectorAll('img')).some(i=>i.height>70 && i.complete))
            }""", arg=start, timeout=2200)
        except BrowserTimeout:
            pass
        batch = items.evaluate_all("""(es,start)=>es.slice(start,start+4).map(e=>{
            const art = Array.from(e.querySelectorAll("img")).find(i=>i.height>70)
            const outer = e.getBoundingClientRect()
            const product = e.querySelector('a[href*="Product/Detail"]')
            return {
                cover:art ? new URL(art.src).pathname : '',
                duration:e.innerText.match(/\\b(?:\\d+:)?\\d\\d:\\d\\d\\b/)?.[0] || '',
                title:e.querySelector('a:not([href])')?.innerText || '',
                product:product?.innerText || '',
                stats:Array.from(e.querySelectorAll('p')).map(x=>x.innerText.trim()).slice(-3),
                pos:[outer.x+8,outer.y+1,outer.right-8,outer.y+190].map(Math.round)
            }
        })""", start)
        if covers:
            screen = Image.open(BytesIO(p.screenshot()))
        for i, row in enumerate(batch, start):
            pos = row.pop("pos")
            if not row["cover"] or not row["duration"] or len(row["stats"]) != 3:
                print(f"略过第 {i + 1} 张未正常显示的视频卡片")
                continue
            row["days"], row["captures"], row["plans"] = row.pop("stats")
            row["key"] = card_key(row)
            if covers:
                screen.crop(pos).convert("RGB").save(covers / (row["key"] + ".jpg"), quality=91)
            rows.append((i, row))
    if n and not rows:
        raise RuntimeError("有列表但未读到任何视频封面，请检查加载或站点布局。")
    return rows


def parse_detail(text, window):
    def number(name):
        m = re.search(name + r"：\s*([\d,]+)", text)
        return int(m[1].replace(",", "")) if m else None

    dates = re.search(rf"投放周期：\s*({DATE})\s*[~～至]\s*({DATE})", text)
    if not dates:
        raise ValueError("未读到投放周期")
    first, last = dates.groups()
    if not window[0] <= first <= last <= window[1]:
        raise ValueError(f"投放周期 {first} 至 {last} 不在指定时间内")
    return dict(first=first, last=last, active_days=number("累计投放"), plan_count=number("关联计划"))


def read_video(p, index, item, target):
    el = cards(p).nth(index)
    el.evaluate("el=>el.scrollIntoView({block:'center'})")
    el.locator('img').first.wait_for(state="attached")
    if not el.evaluate("(e,path)=>Array.from(e.querySelectorAll('img')).some(i=>new URL(i.src).pathname===path)", item["cover"]):
        raise ValueError("列表已刷新，卡片封面发生变化")
    el.click(position={"x": 145, "y": 96})
    p.mouse.move(8, 8)
    dialog = p.locator(".ant-modal:visible").last
    try:
        link = dialog.locator('a[href*="Product/Plan/"]').first
        link.wait_for()
        dialog.get_by_text("投放周期：", exact=False).first.wait_for()
        detail = parse_detail(dialog.inner_text(), period())
        detail["url"] = link.evaluate("e=>e.href.split('?')[0]")
        player = dialog.locator("video").first
        player.wait_for(state="attached")
        src = player.evaluate("v=>v.currentSrc || v.src")
        bits = urlsplit(src)
        if bits.scheme != "https" or not dataeye(bits.hostname or ""):
            raise ValueError("当前播放器没有可用的 DataEye 视频源")
        # Consume only this signed URL while the authorized player is open.
        # Never record temporary URLs, request headers or cookies in the run.
        reply = p.context.request.get(src, timeout=75000, max_redirects=0)
        try:
            if reply.status != 200:
                raise ValueError(f"素材请求返回 HTTP {reply.status}")
            target.write_bytes(reply.body())
        finally:
            reply.dispose()
        return detail
    finally:
        if dialog.is_visible():
            close = dialog.locator(".ant-modal-close")
            if close.is_visible():
                close.click()
            else:
                p.keyboard.press("Escape")
            dialog.wait_for(state="hidden", timeout=3500)
