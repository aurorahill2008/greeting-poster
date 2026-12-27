"""Publish one reviewed file. Never print raw CLI responses or auto-retry writes."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from validate import load


def fingerprint(batch):
    return {f: hashlib.sha256((batch / f).read_bytes()).hexdigest()
            for f in ("index.html", "private.json", "poster.html")}


def cli(*args):
    exe = shutil.which("hsk-cli")
    if not exe:
        raise RuntimeError("请先安装 @aweray/hsk-cli")
    command = [exe]
    if os.name == "nt" and Path(exe).suffix.lower() != ".exe":
        root = Path(exe).parent
        paths = [root / "node_modules/@aweray/hsk-cli/bin/hsk-cli.js",
                 root.parent / "@aweray/hsk-cli/bin/hsk-cli.js"]
        script = next((p for p in paths if p.is_file()), None)
        if not script:
            raise RuntimeError("请检查 npm 全局安装路径")
        command = ["node", str(script)]
    try:
        proc = subprocess.run([*command, *args, "--format", "json"], capture_output=True,
                              timeout=90, stdin=subprocess.DEVNULL)
        result = json.loads(proc.stdout)
    except (subprocess.TimeoutExpired, ValueError, OSError):
        raise RuntimeError("CLI 结果不明，请先查控制台，勿重复发布") from None
    if proc.returncode or result.get("success") is False:
        raise RuntimeError("CLI 未确认成功，请核实登录、资源与额度，勿重复发布")
    return result


def field(obj, *keys):
    for source in (obj, obj.get("data") or {}):
        if isinstance(source, dict):
            for key in keys:
                if key in source:
                    return source[key]
    return None


def clean_url(url):
    parts = urlsplit(url or "")
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or parts.query or parts.fragment or "?" in url or "#" in url):
        raise ValueError("缺少可公开的 HTTPS 地址，请到控制台核实")
    return url


def check_body(batch, url):
    clean_url(url)
    expected = (batch / "index.html").read_bytes()
    try:
        with urlopen(url, timeout=20) as response:
            final = clean_url(response.geturl())
            if (response.status != 200 or response.headers.get_content_type() != "text/html"
                    or response.read(len(expected) + 1) != expected):
                raise ValueError("线上文件与已审核的网页不一致")
            return final
    except OSError:
        raise RuntimeError("公网读取失败，请检查现有资源") from None


def assert_reviewed(batch):
    if any((batch / f).is_symlink() for f in ("index.html", "poster.html", "private.json")):
        raise ValueError("请使用普通文件")
    if load(batch / "preview/review.json") != fingerprint(batch):
        raise ValueError("内容已改变，请重新制作并审核预览")


def publish(batch, approved=False):
    if not approved:
        raise ValueError("需明确授权公开无敏感内容的 index.html")
    assert_reviewed(batch)
    if field(cli("auth", "status"), "authenticated") is not True:
        raise ValueError("请制作人在本机完成 hsk-cli auth login")
    context = dict(task_goal="share_file", content_sensitivity="non_sensitive",
                   reviewed_files="index.html", sensitivity_signals="none")
    with (batch / "attempt.lock").open("x") as f:
        f.write("Check the existing Drop resource before any new attempt.")
    result = cli("file-hosting", str((batch / "index.html").resolve()), "--timeout", "15",
                 "--context", json.dumps(context, separators=(",", ":")))
    rid = field(result, "resource_id", "resourceId")
    if rid and re.fullmatch(r"[\w-]+", str(rid)):
        (batch / "resource.txt").write_text(str(rid), encoding="utf8")
    if field(result, "claimed") is not True or field(result, "status") == "pending":
        raise ValueError("待认领，请本人在花生壳控制台处理，再用 check 核实，勿重复发布")
    if not rid:
        raise ValueError("请在控制台确认资源编号后执行 check")
    return confirm(batch, str(rid), field(result, "public_url", "publicUrl"))


def confirm(batch, rid, fallback=None):
    assert_reviewed(batch)
    if not re.fullmatch(r"[\w-]+", rid):
        raise ValueError("资源编号格式错误")
    known = batch / "resource.txt"
    if known.exists() and known.read_text(encoding="utf8") != rid:
        raise ValueError("与本批次资源不符")
    result = cli("file-hosting-detail", "--resource-id", rid)
    data = result.get("data") or {}
    status = data.get("status", result.get("status"))
    if (field(result, "claimed") is not True or status != "active"
            or data.get("claimed") is False or field(result, "valid") is False
            or str(field(result, "resource_id", "resourceId") or rid) != rid):
        raise ValueError("未核实已认领且有效的资源，请检查控制台")
    url = check_body(batch, field(result, "public_url", "publicUrl", "url") or fallback)
    receipt = dict(url=url, resource=rid, files=fingerprint(batch))
    target = batch / "drop.json"
    if target.exists():
        if load(target) != receipt:
            raise ValueError("资源或内容已变化，请重新预览")
    else:
        with target.open("x", encoding="utf8") as f:
            json.dump(receipt, f)
    print("资源已核实，请在控制台确认到期时间和账户归属")
    return url


def verified_url(batch):
    receipt = load(batch / "drop.json")
    return confirm(batch, receipt["resource"], receipt["url"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", type=Path)
    parser.add_argument("action", choices=["publish", "check"])
    parser.add_argument("--approved-public", action="store_true")
    parser.add_argument("--id")
    args = parser.parse_args()
    if args.action == "publish":
        publish(args.batch, args.approved_public)
    else:
        confirm(args.batch, args.id or (args.batch / "resource.txt").read_text(encoding="utf8"))
