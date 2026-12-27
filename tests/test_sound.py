import sys
import unittest
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from generate import launch
from sound import attach


class SoundTest(unittest.TestCase):
    def test_invalid_combinations(self):
        for args in [("silent", "x"), ("music",), ("effects",), ("both", "x", "y", "bad")]:
            with self.assertRaises(ValueError):
                attach("", *args)

    def test_browser_modes(self):
        template = (ROOT / "examples/card.html").read_text(encoding="utf8")
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            path = Path(tmp) / "test.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setparams((1, 2, 8000, 0, "NONE", ""))
                wav.writeframes(bytes(48000))
            browser = launch(pw)
            for mode in ("both", "music", "effects", "silent"):
                music = mode in ("both", "music")
                effect = mode in ("both", "effects")
                for source in (["uploaded", "generated"] if music else [None]):
                    with self.subTest(mode=mode, source=source):
                        html = attach(template, mode, path if music else None,
                                      path if effect else None, source)
                        self.assertNotIn(str(path), html)
                        self.assertEqual(html.count("/*GREETING*/"), 1)
                        if mode == "silent":
                            self.assertEqual(html, template)
                        tab = browser.new_page()
                        tab.set_content("""<script>window.tracks=[];
                            window.Audio=class extends Audio {
                              constructor(src){super(src);tracks.push(this)}
                            }</script>""" + html)
                        self.assertEqual(tab.evaluate("tracks.map(t=>t.loop)"),
                                         [True] * music + [False] * effect)
                        tab.click("#open")
                        tab.wait_for_function("tracks.every(t=>!t.paused && t.currentTime>0)")
                        if music or effect:
                            tab.get_by_text("静音").click()
                            self.assertTrue(tab.evaluate("tracks.every(t=>t.paused)"))
                            tab.get_by_text("开启声音").click()
                            tab.evaluate("""Object.defineProperty(document,'hidden',{value:true});
                                document.dispatchEvent(new Event('visibilitychange'))""")
                            self.assertTrue(tab.evaluate("tracks.every(t=>t.paused)"))
                        tab.click("#again")
                        self.assertTrue(tab.evaluate("tracks.every(t=>t.paused && !t.currentTime)"))
                        tab.close()
            browser.close()
