#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GitHub Actions 机器人：验证 + 自动修复模块，输出 fixed/ 成品并生成回帖/结果说明。

输入来源（自动合并进 sources.txt）:
    - GitHub Issue 正文（手机贴链接即可）
    - Actions 页面手动触发填写的 source
    - 直接编辑仓库里的 sources.txt 并提交
定时运行只按 sources.txt 里的已有来源刷新。

用法:
    python fix_bot.py --sources-file sources.txt --out fixed \
        --base-url https://raw.githubusercontent.com/OWNER/REPO/main \
        --from-file new_sources.txt --comment-out comment.md
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
from urllib.parse import unquote, urlparse

from auto import SON_BASE, process
from surge_kit.verify import load_text

SAFE = re.compile(r"[^A-Za-z0-9._-]+")


# ---------------- 来源解析 ----------------

def parse_sources_text(text: str):
    """从自由文本（issue 正文 / 输入框）里提取模块来源：URL 或 son.zhiaon.top slug"""
    out = []
    for raw in (text or "").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        urls = re.findall(r"https?://[^\s<>\"'`)\]]+", s)
        if urls:
            for u in urls:
                u = u.rstrip(".,;:!?，。；：、）)")
                if u and u not in out:
                    out.append(u)
            continue
        tok = s.strip("`'\"“”‘’[]()<>").strip()
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,}", tok) and tok not in out:
            out.append(tok)
    return out


def read_sources_file(path: str):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lines = [ln.rstrip("\n") for ln in f if ln.strip() and not ln.strip().startswith("#")]
    return [ln.strip() for ln in lines]


def write_sources_file(path: str, sources):
    if not sources:
        return
    # 写回时保留文件里的注释头，若文件不存在则补一个说明头
    header = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for ln in f:
                if ln.strip().startswith("#"):
                    header.append(ln.rstrip("\n"))
                else:
                    break
    if not header:
        header = [
            "# 每行一个模块来源：son.zhiaon.top 的 slug，或完整的模块链接",
            "# 在 GitHub 上编辑并提交本文件，Actions 会自动验证、修复并更新 fixed/ 成品",
        ]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(header + list(sources)) + "\n")


def source_to_name(src: str) -> str:
    if "://" not in src:
        base = src
    else:
        path = unquote(urlparse(src).path or "")
        base = os.path.basename(path.rstrip("/"))
    base = re.sub(r"\.(sgmodule|plugin|conf|txt|js|json)$", "", base, flags=re.I)
    base = base.strip(". ")
    base = SAFE.sub("-", base).strip("-")
    return base or "module"


# ---------------- 单模块处理 ----------------

def process_one(src: str, out_dir: str, base_url: str, name: str) -> dict:
    url = src if "://" in src else SON_BASE % src
    res = {
        "name": name, "source": src, "url": url, "status": "FAIL",
        "changes": [], "errors": [], "warns": [], "path": "", "install_url": "",
    }
    try:
        text = load_text(url)
    except Exception as e:  # noqa: BLE001
        res["errors"] = ["下载/读取失败: %s" % str(e)[:160]]
        return res

    new_text, changes, _issues0, issues1 = process(text)
    errs = [i.message for i in issues1 if i.level == "ERROR"]
    wrns = [i.message for i in issues1 if i.level == "WARN"]
    res["changes"] = list(changes)
    res["errors"] = errs
    res["warns"] = wrns

    out_base = os.path.basename(os.path.normpath(out_dir)) or "fixed"
    if errs:
        rel = os.path.join("needs-manual", name + ".sgmodule")
        status = "FAIL"
    else:
        rel = name + ".fixed.sgmodule"
        status = "FIXED" if changes else "OK"
        rel_url = "/".join((out_base, rel.replace(os.sep, "/")))
        res["install_url"] = base_url.rstrip("/") + "/" + rel_url
    os.makedirs(os.path.join(out_dir, os.path.dirname(rel)), exist_ok=True)
    with open(os.path.join(out_dir, rel), "w", encoding="utf-8", newline="\n") as f:
        f.write(new_text)
    res["status"] = status
    res["path"] = "/".join((out_base, rel.replace(os.sep, "/")))
    return res


# ---------------- 输出 ----------------

def _esc(s: str) -> str:
    return (s or "").replace("|", "\\|").replace("\n", " ")


def render_markdown(results, sources_total: int, now: str, note: str = "") -> str:
    ok = sum(1 for r in results if r["status"] == "OK")
    fixed = sum(1 for r in results if r["status"] == "FIXED")
    fail = sum(1 for r in results if r["status"] == "FAIL")
    L = []
    L.append("## Surge 模块验证结果")
    L.append("")
    L.append("时间：%s　共 %d 个来源：✅ 通过 %d · 🔧 自动修复 %d · ❌ 需人工 %d" % (
        now, len(results), ok, fixed, fail))
    if note:
        L.append("")
        L.append(note)
    L.append("")
    if not results:
        L.append("没有识别到模块链接或 slug。请把模块链接（或以 `son.zhiaon.top/m/<slug>.sgmodule` 结尾的地址）贴到 issue 正文里，一行一个。")
        return "\n".join(L) + "\n"

    L.append("| 模块 | 结果 | 说明 | 安装链接（fixed/ 成品） |")
    L.append("|---|---|---|---|")
    for r in results:
        if r["status"] == "OK":
            label = "✅ 验证通过"
            detail = "参数与语法检查全部通过，无需修改"
            if r["warns"]:
                detail += "（提醒：" + "；".join(r["warns"]) + "）"
        elif r["status"] == "FIXED":
            label = "🔧 已自动修复"
            detail = "；".join(r["changes"])
        else:
            label = "❌ 需人工处理"
            detail = "；".join(r["errors"]) or "未知错误（文件已存 `%s`）" % r["path"]
        link = "`%s`" % r["install_url"] if r["install_url"] else "—（不能直接安装，见 `%s`）" % r["path"]
        L.append("| `%s` | %s | %s | %s |" % (r["name"], label, _esc(detail)[:400], link))
    L.append("")
    L.append("### 怎么安装 / 更新")
    L.append("")
    L.append("- 复制表格里的安装链接 → Surge「模块」→ 右上角「+」→「从 URL 安装」；装过一次后链接固定不变。")
    L.append("- 以后仓库定时重新验证/修复后，在 Surge 模块详情里点「更新」即可拿到新版。")
    L.append("- 标 ❌ 的模块说明自动修复搞不定（多半是用了未声明参数或缺少原始默认值），需要人工看 `fixed/needs-manual/` 里的文件。")
    return "\n".join(L) + "\n"


def update_status(json_path: str, results):
    data = {}
    if os.path.exists(json_path):
        try:
            data = json.load(open(json_path, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            data = {}
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    for r in results:
        data[r["name"]] = {
            "source": r["source"], "status": r["status"], "changes": r["changes"],
            "errors": r["errors"], "install_url": r["install_url"], "path": r["path"],
            "updated_at": now,
        }
    with open(json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def main():
    ap = argparse.ArgumentParser(description="Surge 模块验证/修复机器人（GitHub Actions 用）")
    ap.add_argument("--sources-file", default="sources.txt", help="长期维护的来源清单")
    ap.add_argument("--from-file", default=None, help="本次新增来源（issue 正文 / 手动输入）")
    ap.add_argument("inputs", nargs="*", help="本次新增来源（命令行直接给出）")
    ap.add_argument("--out", default="fixed", help="成品输出目录")
    ap.add_argument("--base-url", default="", help="成品对外链接前缀（如 raw.githubusercontent.com/.../main）")
    ap.add_argument("--comment-out", default=None, help="结果 Markdown 输出文件")
    args = ap.parse_args()

    new_text = ""
    if args.from_file and os.path.exists(args.from_file):
        new_text = open(args.from_file, encoding="utf-8", errors="replace").read()
    new_sources = parse_sources_text(new_text)
    for x in args.inputs:
        for s in parse_sources_text(x):
            if s not in new_sources:
                new_sources.append(s)

    sources = read_sources_file(args.sources_file)
    added = [s for s in new_sources if s not in sources]
    if added:
        sources += added
        write_sources_file(args.sources_file, sources)

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    results = []
    used_names = {}
    if not args.base_url:
        args.base_url = "."
    os.makedirs(args.out, exist_ok=True)
    for src in sources:
        base = source_to_name(src)
        n = used_names.get(base, 0)
        name = base if n == 0 else "%s-%d" % (base, n + 1)
        used_names[base] = n + 1
        r = process_one(src, args.out, args.base_url, name)
        results.append(r)
        print("[%-5s] %s  <- %s" % (r["status"], r["name"], src))
        for c in r["changes"]:
            print("        fix:", c)
        for e in r["errors"]:
            print("        err:", e)

    # 清理已经不存在的成品（来源被删掉时），保留 needs-manual 让用户自己删
    keep = {os.path.basename(r["path"]) for r in results if r["status"] != "FAIL"}
    for fn in os.listdir(args.out):
        p = os.path.join(args.out, fn)
        if os.path.isfile(p) and fn.endswith(".sgmodule") and fn not in keep:
            os.remove(p)

    update_status(os.path.join(args.out, "status.json"), results)

    note = ""
    if added:
        note = "新增来源 %d 个：%s" % (len(added), "、".join("`%s`" % a for a in added))
    md = render_markdown(results, len(sources), now, note)
    if args.comment_out:
        os.makedirs(os.path.dirname(args.comment_out) or ".", exist_ok=True)
        with open(args.comment_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(md)
    print("\n" + md)
    print("total=%d ok=%d fixed=%d fail=%d" % (
        len(results),
        sum(1 for r in results if r["status"] == "OK"),
        sum(1 for r in results if r["status"] == "FIXED"),
        sum(1 for r in results if r["status"] == "FAIL"),
    ))


if __name__ == "__main__":
    main()
