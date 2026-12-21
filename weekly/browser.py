"""Use the normal DataEye login screen once, then reuse a private browser context."""
import json
import os
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

MATERIAL = "https://adxray.dataeye.com/index/home#/Material"
STATE = Path.home() / ".vdoboom-weekly" / "browser-state.json"


def dataeye(host):
    return host == "dataeye.com" or host.endswith(".dataeye.com")


def save_session(context, path=STATE):
    state = context.storage_state()
    state["cookies"] = [c for c in state["cookies"] if dataeye(c["domain"].lstrip("."))]
    state["origins"] = [o for o in state["origins"] if dataeye(urlsplit(o["origin"]).hostname or "")]
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with os.fdopen(os.open(tmp, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(state, f)
    tmp.replace(path)


@contextmanager
def session(*, interactive=False):
    with sync_playwright() as pw:
        channel = os.environ.get("WEEKLY_CHANNEL", "msedge") or None
        browser = pw.chromium.launch(channel=channel, headless=not interactive)
        try:
            context = browser.new_context(
                storage_state=STATE if STATE.exists() and not interactive else None,
                locale="zh-CN", viewport={"width": 1700, "height": 1040},
                timezone_id="Asia/Shanghai",
            )
            page = context.new_page()
            page.goto(MATERIAL, wait_until="domcontentloaded", timeout=45000)
            yield page
        finally:
            browser.close()


def login():
    with session(interactive=True) as page:
        print("在打开的 Edge 窗口完成 DataEye 登录，进入游戏素材页后将自动关闭。", flush=True)
        for _ in range(1800):
            for tab in page.context.pages:
                if urlsplit(tab.url).hostname != "adxray.dataeye.com":
                    continue
                if (tab.get_by_text("游戏素材", exact=True).first.is_visible()
                        or tab.get_by_text("素材类型", exact=False).first.is_visible()):
                    tab.wait_for_timeout(1500)
                    save_session(page.context)
                    print("已保存本机登录状态。", flush=True)
                    return
            page.wait_for_timeout(1000)
        raise RuntimeError("登录等待超时，请重新执行登录。")
