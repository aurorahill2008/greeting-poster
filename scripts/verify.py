"""Recover each expected link from the PNG, JPG and four recompressed JPGs."""
import argparse
import io
from pathlib import Path

import zxingcpp
from PIL import Image

from validate import fragment, load


def check(image, expected, label):
    found = zxingcpp.read_barcodes(image)
    if [x.text for x in found] != [expected]:
        raise ValueError(f"识别失败或链接不匹配 {label}")


def pair(folder, expected):
    with Image.open(folder / "qr.png") as qr:
        check(qr.convert("RGB"), expected, "PNG")
    with Image.open(folder / "poster.jpg") as poster:
        check(poster, expected, "JPG")
        for width in (720, 540, 375, 320):
            size = (width, round(width * poster.height / poster.width))
            buf = io.BytesIO()
            poster.resize(size, Image.Resampling.LANCZOS).save(buf, "JPEG", quality=70)
            with Image.open(buf) as copy:
                check(copy, expected, width)


def verify(out):
    errors, seen = [], set()
    info = load(out / "manifest.json")
    for item in info["items"]:
        folder = item["folder"]
        code = fragment(item["index"], item["name"])
        if code != item["code"]:
            errors.append(f"{folder} 编码错误")
        if (folder, code) in seen:
            continue
        seen.add((folder, code))
        try:
            pair(out / folder, info["url"] + "#" + code)
        except (ValueError, OSError) as exc:
            errors.append(f"{folder} {exc}")
    if errors or not seen:
        raise ValueError("\n".join(errors) or "无图片")
    print(f"验码通过 {len(info['items'])} 条记录，{len(seen)} 款 × 6 种图像")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    verify(p.parse_args().out)
