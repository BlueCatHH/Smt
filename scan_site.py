#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫描 son.zhiaon.top 全站模块：分类分布 / 来源线索（Loon / QuanX） / 参数体检。

用法:
    python scan_site.py                        # 下载全站并生成 reports/latest.md + .json
    python scan_site.py --refresh              # 强制重新下载所有模块
    python scan_site.py --mods-dir ./son_mods --index-file ./son_modules.json   # 用本地缓存
    python scan_site.py --report reports/latest.md --json-out reports/latest.json
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import datetime
import json
import os
import re
import time
import urllib.request

from surge_kit.verify import check

INDEX_URL = "https://son.zhiaon.top/data/modules.json"
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json,text/plain,*/*",
}

# ---------- 来源线索（Loon / Quantumult X） ----------

LOON_STRONG = [
    ("Loon元数据", r"#!loon_version"),
    ("Argument段", r"(?m)^\s*\[Argument\]"),
    ("Plugin段", r"(?m)^\s*\[Plugin\]"),
    ("Loon脚本行", r"(?m)^\s*(?:http-request|http-response)\s+https?://"),
    ("Loon数组参数", r'argument\s*=\s*"?\s*\[\s*\{'),
    ("Loon单花括号", r'argument\s*=\s*"[^"]*(?<!\{)\{[A-Za-z_\u4e00-\u9fff][^{}]*\}(?!\})'),
    ("Rewrite段", r"(?m)^\s*\[Rewrite\]"),
]
QX_STRONG = [
    ("rewrite_local段", r"(?mi)^\s*\[rewrite_local\]"),
    ("filter_local段", r"(?mi)^\s*\[filter_local\]"),
    ("task_local段", r"(?mi)^\s*\[task_local\]"),
    ("rewrite_remote段", r"(?mi)^\s*\[rewrite_remote\]"),
    ("filter_remote段", r"(?mi)^\s*\[filter_remote\]"),
    ("QX脚本动作", r"\bscript-(?:response|request)-(?:body|header)\b"),
]


def origin_trace(text: str):
    """返回 (loon证据列表, qx证据列表)；只根据文件内容线索推断，不代表绝对来源。"""
    loon, qx = [], []
    for name, pat in LOON_STRONG:
        if re.search(pat, text):
            loon.append(name)
    for name, pat in QX_STRONG:
        if re.search(pat, text):
            qx.append(name)

    urls = re.findall(r"https?://[^\s,，)）\"']+", text)
    for u in urls:
        if re.search(r"(?i)loon", u):
            loon.append("Loon脚本/主页链接")
            break
    for u in urls:
        if re.search(r"(?i)quantumultx|/quanx|/qx/|/qx[-_]|ishowshu/qx|/qx\.|qx-rewrite", u):
            qx.append("QuanX脚本/主页链接")
            break

    if re.search(r"(?i)由\s*loon|loon\s*插件|loon\s*转换|loon\s*移植|from\s+loon|loon\s*版", text):
        loon.append("文字声明(Loon)")
    if re.search(r"(?i)quanx\s*转换|quantumult\s*x\s*转换|qx\s*转换|由\s*quanx|由\s*quantumult|qx\s*移植|qx\s*脚本|quanx\s*脚本", text):
        qx.append("文字声明(QuanX)")
    return sorted(set(loon)), sorted(set(qx))


# ---------- 抓取 ----------

def http_get(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return op.open(req, timeout=30).read().decode("utf-8", "replace")


def fetch_mods(index, mods_dir: str, refresh: bool = False):
    os.makedirs(mods_dir, exist_ok=True)

    def one(m):
        p = os.path.join(mods_dir, m["slug"] + ".sgmodule")
        if (not refresh) and os.path.exists(p) and os.path.getsize(p) > 0:
            return ("cached", m["slug"])
        try:
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(http_get(m["rawUrl"]))
            return ("ok", m["slug"])
        except Exception as e:  # noqa: BLE001
            return ("err:" + str(e)[:80], m["slug"])

    result = collections.Counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        for status, _slug in ex.map(one, index):
            result[status.split(":")[0]] += 1
    return result


# ---------- 统计 ----------

def scan(index, mods_dir: str):
    categories = collections.Counter()
    authors = collections.Counter()
    origins = collections.Counter()
    origin_by_author = collections.defaultdict(collections.Counter)
    errors = []
    warns = []
    code_cnt = collections.Counter()
    param_modules = 0

    for m in index:
        cat = m.get("category") or {}
        cat_name = cat.get("name") if isinstance(cat, dict) else str(cat or "未分类")
        categories[cat_name] += 1
        author = (m.get("author") or "?").split("[")[0].strip()
        authors[author] += 1

        p = os.path.join(mods_dir, m["slug"] + ".sgmodule")
        try:
            t = open(p, encoding="utf-8", errors="replace").read()
        except FileNotFoundError:
            continue

        loon, qx = origin_trace(t)
        if loon and qx:
            kind = "both"
        elif loon:
            kind = "loon"
        elif qx:
            kind = "qx"
        else:
            kind = "none"
        origins[kind] += 1
        origin_by_author[kind][author] += 1

        issues = check(t)
        errs = [i for i in issues if i.level == "ERROR"]
        wrns = [i for i in issues if i.level == "WARN"]
        if any(i.code.startswith("PARAM_") for i in issues):
            param_modules += 1
        for i in errs:
            code_cnt[i.code] += 1
        for i in wrns:
            code_cnt[i.code] += 1
        if errs:
            errors.append({
                "slug": m["slug"], "name": m.get("name"), "author": author,
                "updatedAt": m.get("updatedAt"), "errors": sorted({i.code for i in errs}),
                "messages": [i.message for i in errs],
                "warns": sorted({i.code for i in wrns}),
            })
        elif wrns:
            warns.append({
                "slug": m["slug"], "name": m.get("name"), "author": author,
                "codes": sorted({i.code for i in wrns}),
                "messages": [i.message for i in wrns],
            })

    return {
        "total": len(index), "categories": dict(categories), "authors_top": authors.most_common(10),
        "origins": dict(origins),
        "origin_by_author": {k: v.most_common(8) for k, v in origin_by_author.items()},
        "param_modules": param_modules, "issue_codes": dict(code_cnt),
        "errors": errors, "warns": warns,
    }


def render_md(stats, generated_at):
    L = []
    L.append("# son.zhiaon.top 模块扫描报告")
    L.append("")
    L.append("生成时间：%s；数据源：<%s>" % (generated_at, INDEX_URL))
    L.append("")
    L.append("## 总览")
    L.append("- 模块总数：**%d**" % stats["total"])
    L.append("- 参数相关检查：%d 个模块带参数声明或使用" % stats["param_modules"])
    L.append("- 有 ERROR 的模块：**%d**" % len(stats["errors"]))
    L.append("- 仅有 WARN 的模块：%d" % len(stats["warns"]))
    L.append("")
    L.append("## 站点分类分布")
    L.append("")
    L.append("| 分类 | 数量 |")
    L.append("|---|---|")
    for k, v in sorted(stats["categories"].items(), key=lambda x: -x[1]):
        L.append("| %s | %d |" % (k, v))
    L.append("")
    L.append("## 来源线索推断（Loon / QuanX）")
    L.append("")
    L.append("> 只能根据文件内的残留语法、脚本链接、文字声明推断；无痕迹 ≠ 原生 Surge，也可能是转换得很干净。")
    L.append("")
    o = stats["origins"]
    L.append("| 来源线索 | 模块数 | 占比 |")
    L.append("|---|---|---|")
    for key, label in (("loon", "明确 Loon 线索"), ("qx", "明确 QuanX 线索"), ("both", "两者都有"), ("none", "无来源线索")):
        n = o.get(key, 0)
        L.append("| %s | %d | %.1f%% |" % (label, n, n * 100.0 / max(1, stats["total"])))
    L.append("")
    for key, label in (("loon", "Loon 线索 Top 作者"), ("qx", "QuanX 线索 Top 作者")):
        arr = stats["origin_by_author"].get(key, [])
        if arr:
            L.append("- %s：%s" % (label, "，".join("%s %d" % (a, n) for a, n in arr[:6])))
    L.append("")
    L.append("## 问题代码统计")
    L.append("")
    L.append("| 代码 | 次数 |")
    L.append("|---|---|")
    for k, v in sorted(stats["issue_codes"].items(), key=lambda x: -x[1]):
        L.append("| %s | %d |" % (k, v))
    L.append("")
    L.append("## 有 ERROR 的模块（%d）" % len(stats["errors"]))
    L.append("")
    L.append("| 模块 | 作者 | 问题代码 | 说明 |")
    L.append("|---|---|---|---|")
    for e in stats["errors"]:
        msg = "；".join(e["messages"])[:300].replace("|", "\\|")
        L.append("| %s (`%s`) | %s | %s | %s |" % (
            (e["name"] or "").replace("|", "\\|"), e["slug"], e["author"],
            ",".join(e["errors"]), msg))
    L.append("")
    L.append("## 仅有 WARN 的模块（%d，多为声明了没用到的参数）" % len(stats["warns"]))
    L.append("")
    for w in stats["warns"][:60]:
        L.append("- %s (`%s`, %s)：%s" % (w["name"], w["slug"], w["author"], "；".join(w["messages"])[:160]))
    if len(stats["warns"]) > 60:
        L.append("- ...（其余 %d 个见 JSON）" % (len(stats["warns"]) - 60))
    L.append("")
    L.append("## 修复")
    L.append("")
    L.append("```bash")
    L.append("python auto.py --slug <slug> --out fixed/     # 自动验证 + 修复单个模块")
    L.append("python auto.py <URL或文件>                     # 本地文件 / 任意链接")
    L.append("```")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description="扫描 son.zhiaon.top 全站模块")
    ap.add_argument("--index-url", default=INDEX_URL)
    ap.add_argument("--index-file", default=None, help="本地 modules.json（离线测试用）")
    ap.add_argument("--mods-dir", default="cache/mods", help="模块原文缓存目录")
    ap.add_argument("--refresh", action="store_true", help="忽略缓存重新下载")
    ap.add_argument("--report", default="reports/latest.md")
    ap.add_argument("--json-out", default="reports/latest.json")
    args = ap.parse_args()

    if args.index_file:
        index = json.load(open(args.index_file, encoding="utf-8"))
    else:
        index = json.loads(http_get(args.index_url))

    t0 = time.time()
    fetched = fetch_mods(index, args.mods_dir, refresh=args.refresh)
    print("下载: %s (%.1fs)" % (dict(fetched), time.time() - t0))

    stats = scan(index, args.mods_dir)
    generated_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    os.makedirs(os.path.dirname(args.report) or ".", exist_ok=True)
    with open(args.report, "w", encoding="utf-8") as f:
        f.write(render_md(stats, generated_at))
    if args.json_out:
        os.makedirs(os.path.dirname(args.json_out) or ".", exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump({"generatedAt": generated_at, **stats}, f, ensure_ascii=False, indent=1)

    print("总数 %d | 分类 %d | 来源 %s | ERROR %d | WARN %d" % (
        stats["total"], len(stats["categories"]), stats["origins"],
        len(stats["errors"]), len(stats["warns"])))
    print("报告已写入:", args.report)


if __name__ == "__main__":
    main()
