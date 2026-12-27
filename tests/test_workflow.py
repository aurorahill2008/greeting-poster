import io
import json
import sys
import unittest
from email.message import Message
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import openpyxl
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "examples"
sys.path.insert(0, str(ROOT / "scripts"))

import deploy
from generate import generate
from validate import build, load, prepare
from verify import verify


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.batch = self.root / "test"
        self.people = self.root / "people.csv"

    def sample(self):
        build(ART / "people.csv", ART / "wishes.json", ART, self.batch)

    def test_groups_and_privacy(self):
        self.sample()
        data = load(self.batch / "private.json")
        codes = [r["code"] for r in data["records"]]
        self.assertEqual(len(data["texts"]), 2)
        self.assertEqual(len(codes), 4)
        self.assertEqual(len(set(codes)), 3)
        self.assertEqual(codes[1], codes[2])
        self.assertNotEqual(codes[2], codes[3])
        page = (self.batch / "index.html").read_text(encoding="utf8")
        for text in ("林老师", "虚构联系人", "小满", *codes):
            self.assertNotIn(text, page)
        with self.assertRaises(FileExistsError):
            self.sample()

    def test_missing(self):
        self.people.write_text("称呼,分类\n,朋友\n李,缺篇", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "缺称呼\\n第3行缺祝福"):
            prepare(self.people, load(ART / "wishes.json"))

    def test_excel(self):
        book = openpyxl.Workbook()
        book.active.append(["称呼"])
        book.active.append(["同学"])
        book.create_sheet("其他")
        path = self.root / "demo.xlsx"
        book.save(path)
        with self.assertRaises(ValueError):
            prepare(path, {"祝福": {"": "你好"}})
        rows, texts = prepare(path, {"祝福": {"": "你好"}}, book.active.title)
        self.assertEqual((rows[0]["name"], texts), ("同学", ["你好"]))

    def test_long_and_special(self):
        name = "亲爱的热爱天文和绘画的朋友小星星<🌟>&"
        self.people.write_text("称呼,备注\n" + name + ",<script>", encoding="utf8")
        msg = "</script><b>原样保留</b>\n第二行"
        path = self.root / "content.json"
        path.write_text(json.dumps({"祝福": {"": msg}}))
        build(self.people, path, ART, self.batch)
        generate(self.batch)
        listing = (self.batch / "preview/list.html").read_text(encoding="utf8")
        self.assertNotIn("<script>", listing)
        self.assertIn("&lt;script&gt;", listing)

    def test_public_url(self):
        for url in ("http://example.invalid/", "https://example.invalid/?private",
                    "https://example.invalid/#demo", "https://user@example.invalid"):
            with self.assertRaises(ValueError):
                deploy.clean_url(url)

    def test_unapproved(self):
        self.sample()
        with patch.object(deploy, "cli") as cli:
            with self.assertRaises(ValueError):
                deploy.publish(self.batch)
            with self.assertRaises(FileNotFoundError):
                deploy.publish(self.batch, True)
            cli.assert_not_called()

    def test_mock_drop(self):
        self.sample()
        batch = self.batch
        generate(batch)
        url = "https://example.invalid/test/"
        payload = (batch / "index.html").read_bytes()

        def response(url, timeout):
            stream = io.BytesIO(payload)
            stream.geturl = lambda: url
            stream.status = 200
            stream.headers = Message()
            stream.headers["Content-Type"] = "text/html"
            return stream

        pending = dict(claimed=False, status="pending", resource_id="demo")
        active = dict(claimed=True, data=dict(status="active", public_url=url))
        with patch.object(deploy, "cli") as cli, patch.object(deploy, "urlopen", response):
            cli.side_effect = [dict(authenticated=True), pending, dict(authenticated=True)]
            with self.assertRaisesRegex(ValueError, "待认领"):
                deploy.publish(batch, True)
            self.assertEqual(cli.call_args.args[1], str(batch / "index.html"))
            with self.assertRaises(FileExistsError):
                deploy.publish(batch, True)
            cli.side_effect = None
            cli.return_value = pending
            with self.assertRaises(ValueError):
                deploy.confirm(batch, "demo")
            cli.return_value = active
            self.assertEqual(deploy.confirm(batch, "demo"), url)
            generate(batch, "proof")
            with self.assertRaises(ValueError):
                generate(batch, "final")
            generate(batch, "final", True)
            out = batch / "final"
            self.assertEqual(len(list(out.rglob("poster.jpg"))), 3)
            self.assertEqual(len(list(out.rglob("qr.png"))), 3)
            Image.new("RGB", (128, 128)).save(next(out.rglob("qr.png")))
            with self.assertRaises(ValueError):
                verify(out)
            payload = b"wrong"
            with self.assertRaises(ValueError):
                deploy.verified_url(batch)
            (batch / "poster.html").write_text("changed")
            with self.assertRaisesRegex(ValueError, "内容已改变"):
                deploy.verified_url(batch)
