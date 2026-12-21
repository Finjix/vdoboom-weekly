"""ADXRay acquisition and proposal text. The agent and user decide what to make."""
import argparse
from pathlib import Path

from playwright.sync_api import Error

from . import adx, browser, catalog, preview


def main():
    parser = argparse.ArgumentParser(description="ADXRay 国内游戏 · 近 90 天新增视频")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("login", help="首次登录或重新认证，用独立浏览器窗口登录")
    scan = commands.add_parser("scan", help="采集候选卡片和封面，不下载整批视频")
    fetch = commands.add_parser("fetch", help="按本批编号获取入围视频、日期和分镜预览")
    present = commands.add_parser("proposals", help="校验 concepts.json，输出各方案文字和要发送的参考视频")
    direction = commands.add_parser("direction", help="选案后导出该案的拍摄提纲，不提交生成")
    direction.add_argument("choice", type=int, help="用户选定的方案序号，从 1 开始")
    for command in (scan, fetch, present, direction):
        command.add_argument("--out", type=Path, required=True, help="批次目录，同一批次始终用同一路径")
    scan.add_argument("--keyword", default="", help="默认全游戏，可追加关键词补搜")
    scan.add_argument("--pages", type=int, default=1)
    scan.add_argument("--sort", choices=adx.SORTS, default=adx.SORTS[0])
    scan.add_argument("--tag", choices=["真人", "写实"], default="")
    fetch.add_argument("numbers", type=int, nargs="+", metavar="编号")
    args = parser.parse_args()
    if args.command == "login":
        browser.login()
        return
    out = args.out.resolve()
    if args.command == "proposals":
        print(preview.proposals(out))
        return
    if args.command == "direction":
        print(preview.direction(out, args.choice))
        return
    if args.command == "fetch":
        rows = catalog.pending(out, args.numbers)
        if not rows:
            return
    if not browser.STATE.exists():
        parser.error("尚未登录，请先运行 python -m weekly login")
    if args.command == "scan" and args.pages < 1:
        parser.error("--pages 至少为 1")
    with browser.session() as page:
        if args.command == "scan":
            catalog.scan(page, out, args.keyword, args.sort, args.tag, args.pages)
        else:
            catalog.fetch(page, out, rows)
        browser.save_session(page.context)


if __name__ == "__main__":
    try:
        main()
    except Error as exc:
        raise SystemExit(f"浏览器操作失败（{type(exc).__name__}），请检查登录状态、网络和素材页面。") from None
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
