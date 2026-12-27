"""Offline preview, single live proof or approved production run."""
import argparse
import base64
import html
import io
import json
import re
from pathlib import Path

import segno
from playwright.sync_api import Error, sync_playwright

from validate import load
from verify import verify


def launch(p):
    for channel in ("msedge", "chrome", None):
        try:
            return p.chromium.launch(channel=channel)
        except Error:
            continue
    raise RuntimeError("请安装 Edge 或运行 python -m playwright install chromium")


def slug(text):
    return re.sub(r'[^\w一-龥-]', '_', text)[:24] or "通用"


def preview(tab, batch, private, out):
    page = (batch / "index.html").resolve().as_uri()
    saved = set()
    visited = set()
    for item in private["records"]:
        if item["code"] in visited:
            continue
        visited.add(item["code"])
        i = item["index"]
        for w, h in [(320, 568), (390, 844), (430, 932)]:
            tab.set_viewport_size(dict(width=w, height=h))
            tab.goto(page + "?width=" + str(w) + "#" + item["code"])
            if tab.locator("#open").count():
                tab.locator("#open").click(timeout=2500)
            for key, value in [("name", item["name"]), ("wish", private["texts"][i]),
                               ("sign", private["signature"])]:
                el = tab.locator("#" + key)
                if el.text_content(timeout=2500) != value or (value and not el.is_visible()):
                    raise ValueError(f"网页内容异常 {key} {w}")
                if value and el.evaluate("e=>e.scrollWidth>e.clientWidth+1 || e.scrollHeight>e.clientHeight+1"):
                    raise ValueError(f"文字截断 {key} {w}")
            if tab.evaluate("document.documentElement.scrollWidth>innerWidth"):
                raise ValueError(f"页面超宽 {w}")
            if (i, w) not in saved:
                tab.screenshot(path=out / f"page-{i+1}-{w}.jpg", full_page=True,
                               animations="disabled", quality=88)
                saved.add((i, w))
            if tab.locator("#again").count():
                tab.locator("#again").click(timeout=2500)
                if not tab.locator("#open").is_visible():
                    raise ValueError("重播失败")


def render(tab, template, link, folder, demo):
    folder.mkdir(parents=True)
    qr = segno.make_qr(link, error="h")
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=14, border=4)
    (folder / "qr.png").write_bytes(buf.getvalue())
    uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    tab.set_viewport_size(dict(width=1080, height=1800))
    tab.set_content(template.replace("{{QR}}", uri))
    tab.evaluate("document.fonts.ready")
    if demo:
        tab.evaluate("""() => {
            const mark=document.createElement('div');
            mark.style='position:fixed;top:0;left:0;width:100%;background:#261727;color:white;font:32px/58px sans-serif;z-index:999';
            mark.textContent='本地预览 · 示例码不联网';
            document.body.append(mark)
        }""")
    tab.screenshot(path=folder / "poster.jpg", quality=96, animations="disabled")


def catalog(out, items, url):
    lines = ['<!doctype html><meta charset=utf-8><title>仅供本地检索</title>',
             '<style>body{font:18px/2 sans-serif;margin:5%}a{margin:12px}</style>',
             '<h2>分发清单 · 仅供本地检索</h2>',
             """<input placeholder="搜索称呼、分类或备注" oninput="for(const p of document.querySelectorAll('p'))p.hidden=!p.textContent.includes(this.value)">"""]
    for r in items:
        desc = html.escape(" / ".join([r["group"], r["name"], r["note"]]))
        path = r["folder"]
        lines.append(f'<p>{desc} <a href="{path}/poster.jpg">海报</a><a href="{path}/qr.png">二维码</a></p>')
    (out / "list.html").write_text("\n".join(lines), encoding="utf8")
    (out / "manifest.json").write_text(json.dumps(dict(items=items, url=url),
                                                 ensure_ascii=False), encoding="utf8")


def generate(batch, mode="preview", confirmed=False):
    private = load(batch / "private.json")
    url = "https://example.invalid/"
    if mode != "preview":
        from deploy import verified_url
        url = verified_url(batch)
    if mode == "final":
        proof = load(batch / "proof/manifest.json")
        if not confirmed or proof["url"] != url or proof["items"][0]["code"] != private["records"][0]["code"]:
            raise ValueError("请先完成微信样例核验")
        verify(batch / "proof")
    out = batch / mode
    out.mkdir()
    template = (batch / "poster.html").read_text(encoding="utf8")
    records = private["records"][:1] if mode == "proof" else private["records"]
    paths = {}
    with sync_playwright() as p:
        browser = launch(p)
        tab = browser.new_page()
        tab.route(re.compile("^https?://"), lambda route: route.abort())
        if mode == "preview":
            preview(tab, batch, private, out)
        for r in records:
            code = r["code"]
            if code not in paths:
                folder = f"g-{slug(r['group'])}/{len(paths)+1:04d}-{slug(r['name'])}"
                render(tab, template, url + "#" + code, out / folder, mode == "preview")
                paths[code] = folder
            r["folder"] = paths[code]
        browser.close()
    catalog(out, records, url)
    if mode == "preview":
        first = (batch / "index.html").read_text(encoding="utf8")
        demo = first.replace("location.hash.slice(1)", json.dumps(records[0]["code"]), 1)
        (out / "local-sample.html").write_text(demo, encoding="utf8")
    verify(out)
    if mode == "preview":
        from deploy import fingerprint
        (out / "review.json").write_text(json.dumps(fingerprint(batch)), encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("batch", type=Path)
    p.add_argument("mode", choices=["preview", "proof", "final"])
    p.add_argument("--wechat-confirmed", action="store_true")
    args = p.parse_args()
    generate(args.batch, args.mode, args.wechat_confirmed)
