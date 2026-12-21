from datetime import date
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

from weekly import adx, browser, catalog, media, preview


class Filters(unittest.TestCase):
    window = ["2026-09-23", "2026-12-21"]
    text = """筛选结果
素材类型：视频排序方式：最多计划使用
清除所选
日期范围：
今天 90天
2026-09-23
-
2026-12-21
共找到 3119万+ 组素材
新增素材"""

    def test_inclusive_window(self):
        self.assertEqual(adx.period(date(2026, 12, 21)), self.window)
        self.assertEqual(adx.period(date(2024, 3, 1)), ["2023-12-03", "2024-03-01"])

    def test_reject_stale_results_or_unapplied_tags(self):
        with patch.object(adx, "period", return_value=self.window):
            self.assertEqual(adx.checked_filters(self.text, adx.SORTS[0], ""), "3119万+")
            with self.assertRaises(ValueError):
                adx.checked_filters(self.text, adx.SORTS[0], "真人")
            with self.assertRaises(ValueError):
                adx.checked_filters(self.text.replace("09-23", "11-22"), adx.SORTS[0], "")

    def test_detail_start_is_the_recency_check(self):
        detail = "累计投放：\n89 天\n关联计划：\n3,795 条\n投放周期：\n2026-09-24 ~ 2026-12-21"
        parsed = adx.parse_detail(detail, self.window)
        self.assertEqual((parsed["active_days"], parsed["plan_count"]), (89, 3795))
        for wrong in ("", detail.replace("09-24", "09-22"), detail.replace("12-21", "12-23")):
            with self.assertRaises(ValueError):
                adx.parse_detail(wrong, self.window)

    def test_card_identity_is_independent_of_rank_and_copy(self):
        row = dict(product="游戏", cover="/cover.jpg", duration="00:18")
        self.assertEqual(adx.card_key(row), adx.card_key(dict(row, title="新文案", rank=19)))
        self.assertNotEqual(adx.card_key(row), adx.card_key(dict(row, duration="00:35")))

    def test_login_saves_only_dataeye_origins(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "private" / "state.json"
            context = Mock()
            context.storage_state.return_value = {
                "cookies": [{"domain": ".dataeye.com"}, {"domain": "notdataeye.com"}],
                "origins": [{"origin": "https://adxray.dataeye.com"}, {"origin": "https://dataeye.com.invalid"}],
            }
            browser.save_session(context, path)
            self.assertEqual(catalog.read(path, {})["cookies"], [{"domain": ".dataeye.com"}])
            self.assertEqual(len(catalog.read(path, {})["origins"]), 1)


class Proposals(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name)
        (self.out / "videos").mkdir()
        for suffix in (".mp4", ".jpg"):
            (self.out / "videos" / ("012" + suffix)).touch()
        source = dict(no=12, product="测试游戏", window=Filters.window, first="2026-10-11",
                      seconds=33, plan_count=55, active_days=4,
                      url="https://adxray.dataeye.com/index/home#/Product/Plan/12")
        for name in ("sources", "catalog"):
            catalog.write(self.out / (name + ".json"), [source])
        self.plan = dict(ref="012", kind="双人喜剧", title="暖座", len=12, line="坐吗？", one="抢位",
                         why="变脸", cast="01", risk="抢话", proof="标识", curve="两次反转",
                         delta="新动机", cue="停乐", time=21, start=5,
                         experience=dict(acting="欲言又止", rhythm="前密后疏", camera="双人中景",
                                         comedy="慢半拍", placement="借升炉点名", beats=[
                                             dict(src=5, at=0, name="抢座", watch="</script>抢拍", play="两人伸手"),
                                             dict(src=17.2, at=9, name="改口", watch="转头", play="无尽冬日", brand=True)]))

    def test_proposals_and_direction_share_cues(self):
        catalog.write(self.out / "concepts.json", [dict(self.plan, title="未选中的方向"), self.plan])
        files = set(self.out.iterdir())
        text = preview.proposals(self.out)
        self.assertEqual(set(self.out.iterdir()), files)
        for part in ("方案 1 · 未选中的方向", "方案 2 · 暖座", "新片 9 秒 · 改口 · 植入", "原片 17.2 秒",
                     "两人伸手", (self.out / "videos/012.mp4").as_posix()):
            self.assertIn(part, text)
        self.assertEqual(text.count("videos/012.mp4"), 3)
        with self.assertRaisesRegex(ValueError, "请选择方案"):
            preview.direction(self.out, 0)
        target = preview.direction(self.out, 2)
        text = target.read_text(encoding="utf-8")
        for part in ("videos/012.mp4", "欲言又止", "前密后疏", "双人中景", "慢半拍", "借升炉点名",
                     "新片 9 秒 · 改口 · 植入", "原片 17.2 秒", "停乐", "两人伸手"):
            self.assertIn(part, text)
        self.assertNotIn("未选中的方向", text)
        target.write_text("用户修改", encoding="utf-8")
        draft = preview.direction(self.out, 2)
        self.assertEqual(target.read_text(encoding="utf-8"), "用户修改")
        self.assertEqual(draft.read_text(encoding="utf-8"), text)

    def test_invalid_timing_and_missing_observations(self):
        exp = self.plan["experience"]
        first, last = exp["beats"]
        for changes, reason in [
            (dict(acting=" "), "表演"), (dict(placement=""), "植入"),
            (dict(beats=[]), "节拍"), (dict(beats=[first]), "brand"),
            (dict(beats=[dict(first, at=1), last]), "新片时间"),
            (dict(beats=[dict(first, src=4), last]), "原片时间"),
            (dict(beats=[first, dict(last, src=21)]), "原片时间"),
            (dict(beats=[first, dict(last, at=0)]), "新片时间"),
            (dict(beats=[first, dict(last, at=12)]), "新片时间"),
            (dict(beats=[first, dict(last, watch="")]), "原片观察"),
            (dict(beats=[first, dict(last, play="")]), "新片拍法"),
        ]:
            with self.subTest(changes=changes):
                catalog.write(self.out / "concepts.json", [dict(self.plan, experience=dict(exp, **changes))])
                with self.assertRaisesRegex(ValueError, reason):
                    preview.proposals(self.out)

    def test_readme_example_is_usable(self):
        readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
        example = json.loads(readme.split("```json", 1)[1].split("```", 1)[0])
        catalog.write(self.out / "concepts.json", example)
        self.assertTrue(preview.proposals(self.out))
        self.assertTrue(preview.direction(self.out, 1).exists())


class Archive(unittest.TestCase):
    def test_proposals_use_local_sources_and_bounds(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            (out / "videos").mkdir()
            for suffix in (".mp4", ".jpg"):
                (out / "videos" / ("012" + suffix)).touch()
            source = dict(no=12, product="游戏", window=Filters.window, first="2026-10-11",
                          seconds=18.2, plan_count=55, active_days=4,
                          url="https://adxray.dataeye.com/index/home#/Product/Plan/12")
            for name in ("sources", "catalog"):
                catalog.write(out / (name + ".json"), [source])
            concept = dict(ref="012", kind="探险", title="</script>标题", len=23, line="问句",
                           one="梗概", why="依据", story=[["0–3", "疑问", "行动"]],
                           cast="03", risk="道具", proof="标识", curve="观察", delta="差异",
                           cue="鼓点", time=13, start=3, stops=[[4, "回看"]])
            catalog.write(out / "concepts.json", [concept])
            page = preview.proposals(out)
            for part in ("videos/012.mp4", source["url"], "</script>标题", "疑问", "原片 4 秒 · 回看"):
                self.assertIn(part, page)
            with self.assertRaisesRegex(ValueError, "补齐 experience"):
                preview.direction(out, 1)
            catalog.write(out / "concepts.json", [dict(concept, time=25)])
            with self.assertRaisesRegex(ValueError, "超出参考时长"):
                preview.proposals(out)

    def test_similarity_requires_multiple_informative_frames(self):
        f = ["aaaaf99aaca00000", "6b7a5c4d1ebe932a", "567890abcdeff00f", None]
        self.assertTrue(media.similar(f, [f[0], f[1], "567890abcdeff00e", None]))
        self.assertFalse(media.similar(f, [None, f[1], f[2], None]))
        self.assertFalse(media.similar(f, ["0", "0", "0", None]))

    def test_rank_moves_and_history(self):
        with TemporaryDirectory() as temp:
            out = Path(temp) / "new"
            old = Path(temp) / "old"
            old.mkdir()
            out.mkdir()
            q = dict(keyword="", sort=adx.SORTS[0], tag="")
            rows = [dict(no=n, query=q, page=1, key=str(n)) for n in (1, 2, 3)]
            catalog.write(out / "catalog.json", rows)
            catalog.write(old / "catalog.json", [rows[1]])
            catalog.write(old / "sources.json", [{"key": "2"}])
            with (patch.object(adx, "search"), patch.object(adx, "read_cards", return_value=[(0, rows[1]), (7, rows[0])]),
                  patch.object(adx, "read_video", return_value={}) as grab, patch.object(catalog, "accept")):
                with self.assertRaisesRegex(RuntimeError, "003"):
                    catalog.fetch(Mock(), out, catalog.pending(out, [1, 2, 3]))
                self.assertEqual(grab.call_count, 1)
                self.assertEqual(grab.call_args.args[1], 7)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "需要 FFmpeg")
    def test_download_validation_and_resume(self):
        with TemporaryDirectory() as temp:
            out = Path(temp) / "run"
            out.mkdir()
            tmp = out / "incoming.mp4"
            item = dict(no=1, duration="00:04", product="测试", key="abc")
            detail = dict(first="2026-12-01", url="https://example.invalid/1")
            tmp.write_bytes(b"<html>login</html>")
            with self.assertRaises(ValueError):
                catalog.accept(out, item, detail, tmp)
            self.assertFalse((out / "sources.json").exists())
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x96:r=10",
                            "-f", "lavfi", "-i", "sine=frequency=440", "-t", "4", "-c:v", "libx264",
                            "-c:a", "aac", str(tmp)], check=True)
            catalog.accept(out, item, detail, tmp)
            saved = json.loads((out / "sources.json").read_text(encoding="utf-8"))[0]
            self.assertEqual(saved["audio"], "aac")
            self.assertTrue((out / saved["file"]).with_suffix(".jpg").is_file())
            shutil.copyfile(out / saved["file"], tmp)
            catalog.accept(out, dict(item, no=2), detail, tmp)
            self.assertEqual(catalog.read(out / "sources.json", [])[1]["duplicate"], detail["url"])
            catalog.write(out / "catalog.json", [item, dict(item, no=2)])
            self.assertEqual(catalog.pending(out, [1, 2]), [])
            (out / saved["file"]).write_bytes(b"damaged video")
            self.assertEqual(catalog.pending(out, [1, 2]), [item])
