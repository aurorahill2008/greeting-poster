"""Build a private batch and one self-contained public document."""
import argparse
import base64
import csv
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(path, sheet=None):
    if path.suffix.lower() == ".xlsx":
        import openpyxl
        book = openpyxl.load_workbook(path, read_only=True)
        try:
            if not sheet and len(book.sheetnames) != 1:
                raise ValueError("多工作表，请用 --sheet 指定名单页")
            for row in book[sheet or book.sheetnames[0]].rows:
                if any(c.data_type in ("f", "e") for c in row):
                    raise ValueError("请先核实表格公式或错误值，并转为纯文本")
                yield [c.value for c in row]
        finally:
            book.close()
    elif path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            yield from csv.reader(f)
    else:
        raise ValueError("支持 CSV 或 XLSX")


def fragment(index, name):
    data = json.dumps([index, name], ensure_ascii=False, separators=(",", ":"))
    return base64.urlsafe_b64encode(data.encode()).decode().rstrip("=")


def prepare(people, wishes, sheet=None):
    mapping = wishes["祝福"]
    if not isinstance(mapping, dict) or not isinstance(wishes.get("署名", ""), str):
        raise ValueError("请按示例提供祝福映射与署名")
    data = rows(people, sheet)
    head = [str(c or "").strip() for c in next(data, [])]
    if "称呼" not in head or any(head.count(k) > 1 for k in ("称呼", "分类", "备注")):
        raise ValueError("需唯一的称呼列，分类和备注列可选")
    messages, records, issues = [], [], []
    for n, values in enumerate(data, 2):
        if not any(str(x).strip() for x in values if x is not None):
            continue
        if len(values) > len(head):
            issues.append(f"第{n}行列数过多")
            continue
        row = {k: str(v).strip() if v is not None else "" for k, v in zip(head, values)}
        name, group = row.get("称呼", ""), row.get("分类", "")
        msg = mapping.get(group)
        if not name:
            issues.append(f"第{n}行缺称呼")
        if not isinstance(msg, str) or not msg.strip():
            issues.append(f"第{n}行缺祝福，分类为 {group or '空白'}")
            continue
        if msg not in messages:
            messages.append(msg)
        i = messages.index(msg)
        records.append(dict(name=name, group=group, note=row.get("备注", ""),
                            index=i, code=fragment(i, name)))
    if issues or not records:
        raise ValueError("\n".join(issues) or "名单为空")
    return records, messages


RUNTIME = r"""
const [texts, signature] = __PUBLIC_DATA__;
function showGreeting(){
  try {
    const code=location.hash.slice(1).replace(/-/g,'+').replace(/_/g,'/');
    const raw=Uint8Array.from(atob(code.padEnd(Math.ceil(code.length/4)*4,'=')), c=>c.charCodeAt(0));
    const [i,n]=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
    if(!Number.isInteger(i)||!texts[i]||typeof n!=='string'||!n) throw Error();
    document.querySelector('#name').textContent=n;
    document.querySelector('#wish').textContent=texts[i];
    document.querySelector('#sign').textContent=signature;
  } catch { document.querySelector('#wish').textContent='请使用完整的祝福链接打开'; }
}
showGreeting();
"""


def build(people, wishes, art, out, sheet=None):
    config = load(wishes)
    records, texts = prepare(people, config, sheet)
    page = (art / "card.html").read_text(encoding="utf8")
    poster = (art / "poster.html").read_text(encoding="utf8")
    if page.count("/*GREETING*/") != 1 or poster.count("{{QR}}") != 1:
        raise ValueError("缺少唯一的网页或海报插槽")
    payload = json.dumps([texts, config.get("署名", "")], ensure_ascii=True).replace("<", "\\u003c")
    page = page.replace("/*GREETING*/", RUNTIME.replace("__PUBLIC_DATA__", payload))
    out.mkdir(parents=True, exist_ok=False)
    (out / "index.html").write_text(page, encoding="utf8", newline="")
    (out / "poster.html").write_text(poster, encoding="utf8")
    private = dict(records=records, texts=texts, signature=config.get("署名", ""))
    (out / "private.json").write_text(json.dumps(private, ensure_ascii=False), encoding="utf8")
    print(f"{len(records)} 条记录，{len(set(r['code'] for r in records))} 款，{len(texts)} 篇")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("people", "wishes", "art", "out"):
        p.add_argument(key, type=Path)
    p.add_argument("--sheet")
    build(**vars(p.parse_args()))
