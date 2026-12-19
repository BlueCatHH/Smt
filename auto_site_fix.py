#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日全站自动体检 + 自动修复（GitHub Actions 定时跑，无需人工介入）。

- 拉取 son.zhiaon.top 的 modules.json，按 updatedAt 只下载新增/有变化的模块（其余用缓存）
- 对全部模块做参数/语法体检：没问题的跳过；有 ERROR 的自动修复
- 修复成功的写入 fixed/auto/<slug>.fixed.sgmodule；修不了的写入 fixed/auto/needs-manual/
- 生成 fixed/auto/INDEX.md：所有"有问题的模块"清单 + 可直接安装的修复链接
- 同时写 fixed/auto/status.json 记录最近一次检查

用法:
    python auto_site_fix.py --out fixed/auto --base-url https://raw.githubusercontent.com/BlueCatHH/Smt/main
    python auto_site_fix.py --index-file ../son_modules.json --mods-dir ../son_mods   # 离线测试
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import json
import os
import re
import sys
import traceback
import urllib.request

from auto import process
from surge_kit.verify import check

INDEX_URL = "https://son.zhiaon.top/data/modules.json"
# son.zhiaon.top 在 Cloudflare 后面，对 curl/python 之类 UA 会返回 403；必须用浏览器 UA
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def http_get(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return op.open(req, timeout=30).read().decode("utf-8", "replace")


def load_index(index_url: str, index_file: str | None):
    if index_file:
        return json.load(open(index_file, encoding="utf-8"))
    return json.loads(http_get(index_url))


def sync_mods(index, mods_dir: str, meta_path: str, refresh: bool = False):
    """只下载新增 / updatedAt 变化的模块，返回 (fetched, cached, errors)"""
    os.makedirs(mods_dir, exist_ok=True)
    os.makedirs(os.path.dirname(meta_path) or ".", exist_ok=True)
    meta = {}
    if os.path.exists(meta_path):
        try:
            meta = json.load(open(meta_path, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            meta = {}

    def one(m):
        slug = m["slug"]
        p = os.path.join(mods_dir, slug + ".sgmodule")
        sig = str(m.get("updatedAt") or "")
        have = os.path.exists(p) and os.path.getsize(p) > 0
        if not refresh and have and (slug not in meta or meta.get(slug) == sig):
            return ("cached", slug, sig)
        try:
            text = http_get(m["rawUrl"])
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            return ("fetched", slug, sig)
        except Exception as e:  # noqa: BLE001
            if have:
                return ("cached", slug, str(meta.get(slug) or sig))
            return ("err:" + str(e)[:60], slug, sig)

    stats = {"fetched": 0, "cached": 0, "err": 0}
    errs = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        for kind, slug, sig in ex.map(one, index):
            if kind.startswith("err:"):
                stats["err"] += 1
                errs.append((slug, kind[4:]))
            else:
                stats[kind] += 1
                meta[slug] = sig
    # 清掉已下线模块的元信息
    valid = {m["slug"] for m in index}
    meta = {k: v for k, v in meta.items() if k in valid}
    with open(meta_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta, f, ensure_ascii=False, indent=0, sort_keys=True)
    return stats, errs


def author_of(m) -> str:
    return (m.get("author") or "?").split("[")[0].strip()


def esc(s: str) -> str:
    return (s or "").replace("|", "\\|").replace("\n", " ")


def one_line(s, limit: int = 140) -> str:
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= limit else s[:limit - 1] + "…"


def load_extras(path: str):
    """手动维护的额外条目（不在 son.zhiaon.top 索引里、但已转换好的模块）。"""
    if not path or not os.path.exists(path):
        return []
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return []
    return data if isinstance(data, list) else []


def build_catalog(now: str, index, problems, ok: int, checked=None, extras=None):
    """给安装页用的全量模块目录：名称/作者/分类/标签/描述 + 体检状态。"""
    prob = {e["slug"]: e for e in problems}
    items = []
    cat_count = {}
    fixed_n = fail_n = unknown_n = 0
    for m in index:
        slug = m.get("slug")
        if not slug:
            continue
        cat = ((m.get("category") or {}).get("name") or "其他").strip() or "其他"
        tags = [str(t) for t in (m.get("tags") or [])][:8]
        item = {
            "slug": slug,
            "name": (m.get("name") or slug).strip(),
            "author": author_of(m),
            "category": cat,
            "tags": tags,
            "desc": one_line(m.get("description"), 140),
        }
        e = prob.get(slug)
        if e and e.get("status") == "FIXED":
            item["status"] = "FIXED"
            item["install_url"] = e.get("install_url") or ""
            item["changes"] = e.get("changes") or []
            fixed_n += 1
        elif e:
            item["status"] = "FAIL"
            item["errors"] = e.get("errors") or []
            fail_n += 1
        elif checked is not None and slug not in checked:
            item["status"] = "UNKNOWN"
            unknown_n += 1
        else:
            item["status"] = "OK"
        cat_count[cat] = cat_count.get(cat, 0) + 1
        items.append(item)

    # 额外收录：不在 son 索引里、但已经人工/工具转换好的模块（排在最前面）
    seen = {it["slug"] for it in items}
    extra_items = []
    for x in (extras or []):
        slug = x.get("slug")
        if not slug or slug in seen:
            continue
        seen.add(slug)
        cat = (x.get("category") or "其他").strip() or "其他"
        status = x.get("status") or "FIXED"
        item = {
            "slug": slug,
            "name": (x.get("name") or slug).strip(),
            "author": x.get("author") or "",
            "category": cat,
            "tags": [str(t) for t in (x.get("tags") or [])][:8],
            "desc": one_line(x.get("desc"), 140),
            "status": status,
            "extra": True,
        }
        if status == "FIXED":
            item["install_url"] = x.get("install_url") or ""
            item["changes"] = x.get("changes") or []
            if x.get("aliases"):
                item["aliases"] = x.get("aliases") or []
            if x.get("source_url"):
                item["source_url"] = x.get("source_url")
            fixed_n += 1
        elif status == "FAIL":
            item["errors"] = x.get("errors") or []
            fail_n += 1
        else:
            unknown_n += 1
        cat_count[cat] = cat_count.get(cat, 0) + 1
        extra_items.append(item)

    items = extra_items + items
    categories = [{"name": k, "count": v} for k, v in sorted(cat_count.items(), key=lambda kv: (-kv[1], kv[0]))]
    return {
        "checked_at": now,
        "total": len(items),
        "ok": ok,
        "fixed": fixed_n,
        "fail": fail_n,
        "unknown": unknown_n,
        "categories": categories,
        "items": items,
    }


def run(index, mods_dir: str, out_dir: str, base_url: str, extras=None):
    # GitHub runner 是 UTC；页面和 INDEX 面向北京时间，统一按 UTC+8 记录
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    base = base_url.rstrip("/")
    out_base = os.path.basename(os.path.normpath(out_dir)) or "auto"
    # 输出链接前缀要包含 out_dir 相对仓库根的路径（如 fixed/auto）
    rel_out = out_dir.replace("\\", "/").strip("/")
    if rel_out.startswith("./"):
        rel_out = rel_out[2:]

    problems = []
    ok = 0
    modules = {}
    checked = set()
    for m in index:
        slug = m["slug"]
        modules[slug] = [m.get("name") or slug, author_of(m)]
        p = os.path.join(mods_dir, slug + ".sgmodule")
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except FileNotFoundError:
            continue
        checked.add(slug)
        issues = check(text)
        errs = [i for i in issues if i.level == "ERROR"]
        if not errs:
            ok += 1
            continue

        new_text, changes, _i0, issues1 = process(text)
        left = [i.message for i in issues1 if i.level == "ERROR"]
        entry = {
            "slug": slug, "name": m.get("name") or slug, "author": author_of(m),
            "source": "https://son.zhiaon.top/m/%s.sgmodule" % slug,
            "original_errors": sorted({i.code for i in errs}),
            "changes": changes,
        }
        if left:
            rel = "needs-manual/%s.sgmodule" % slug
            entry.update(status="FAIL", errors=left, install_url="")
        else:
            rel = "%s.fixed.sgmodule" % slug
            entry.update(status="FIXED", errors=[],
                         install_url="%s/%s/%s" % (base, rel_out, rel))
        dst = os.path.join(out_dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_text)
        entry["path"] = "%s/%s" % (rel_out, rel)
        problems.append(entry)

    # 清理已不需要的旧成品（问题被作者修好了 / 模块下线）
    keep_fixed = {e["slug"] + ".fixed.sgmodule" for e in problems if e["status"] == "FIXED"}
    keep_manual = {e["slug"] + ".sgmodule" for e in problems if e["status"] == "FAIL"}
    for fn in list(os.listdir(out_dir)) if os.path.isdir(out_dir) else []:
        fp = os.path.join(out_dir, fn)
        if os.path.isfile(fp) and fn.endswith(".sgmodule") and fn not in keep_fixed:
            os.remove(fp)
    nm = os.path.join(out_dir, "needs-manual")
    if os.path.isdir(nm):
        for fn in os.listdir(nm):
            if fn.endswith(".sgmodule") and fn not in keep_manual:
                os.remove(os.path.join(nm, fn))

    fixed = [e for e in problems if e["status"] == "FIXED"]
    fail = [e for e in problems if e["status"] == "FAIL"]

    L = []
    L.append("# son.zhiaon.top 全站自动体检 & 修复索引")
    L.append("")
    L.append("最近检查：%s　｜　每天 09:40（北京时间）自动重跑，无需人工操作" % now)
    L.append("")
    L.append("- 全站模块：**%d**　体检有 ERROR：**%d**（自动修复 **%d** · 需人工 **%d**）" % (
        len(index), len(problems), len(fixed), len(fail)))
    L.append("- **没出现在下面表格里的模块 = 体检通过**，直接安装站里的原链接即可。")
    L.append("- 出现过的模块若以后被作者修好，会自动从这里消失。")
    L.append("")
    L.append("## 可直接安装的已修复模块（%d）" % len(fixed))
    L.append("")
    if fixed:
        L.append("| 模块 | 作者 | 修复内容 | 安装链接 |")
        L.append("|---|---|---|---|")
        for e in fixed:
            L.append("| %s (`%s`) | %s | %s | `%s` |" % (
                esc(e["name"]), e["slug"], esc(e["author"]),
                esc("；".join(e["changes"]))[:360], e["install_url"]))
    else:
        L.append("（当前没有需要修复的模块）")
    L.append("")
    L.append("## 自动修复搞不定、需人工（%d）" % len(fail))
    L.append("")
    if fail:
        L.append("| 模块 | 作者 | 未解决问题 | 文件 |")
        L.append("|---|---|---|---|")
        for e in fail:
            L.append("| %s (`%s`) | %s | %s | `%s` |" % (
                esc(e["name"]), e["slug"], esc(e["author"]),
                esc("；".join(e["errors"]))[:300], e["path"]))
    else:
        L.append("（无）")
    L.append("")
    L.append("## 说明")
    L.append("")
    L.append("- 安装：把链接复制到 Surge「模块」→ 右上角「+」→「从 URL 安装」。链接固定，自动修复更新后点「更新」即可。")
    L.append("- 这里只是静态体检（占位符 / 写死参数 / Loon·QuanX 残留等），不会执行模块里的脚本。")
    L.append("- 任意其他来源（GitHub 等）的模块仍需手动提交：新建 Issue 贴链接，或编辑 `sources.txt`。")
    L.append("")

    os.makedirs(out_dir, exist_ok=True)
    err_file = os.path.join(out_dir, "_last_error.txt")
    if os.path.exists(err_file):
        os.remove(err_file)
    with open(os.path.join(out_dir, "INDEX.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(out_dir, "status.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"checked_at": now, "total": len(index), "ok": ok,
                   "modules": modules, "problems": problems}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    catalog = build_catalog(now, index, problems, ok, checked, extras=extras)
    with open(os.path.join(out_dir, "catalog.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(catalog, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    return {
        "total": len(index), "ok": ok, "problems": len(problems),
        "fixed": len(fixed), "fail": len(fail), "unknown": catalog["unknown"],
    }


def main():
    ap = argparse.ArgumentParser(description="全站自动体检 + 自动修复")
    ap.add_argument("--index-url", default=INDEX_URL)
    ap.add_argument("--index-file", default=None)
    ap.add_argument("--mods-dir", default="cache/mods")
    ap.add_argument("--meta-file", default="cache/meta.json")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--out", default="fixed/auto")
    ap.add_argument("--base-url", default="https://raw.githubusercontent.com/BlueCatHH/Smt/main")
    ap.add_argument("--extras", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "extras.json"))
    args = ap.parse_args()

    index = load_index(args.index_url, args.index_file)
    stats, errs = sync_mods(index, args.mods_dir, args.meta_file, refresh=args.refresh)
    print("sync:", stats, ("download errors: %d" % len(errs)) if errs else "")
    extras = load_extras(args.extras)
    s = run(index, args.mods_dir, args.out, args.base_url, extras=extras)
    print("result:", s)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        tb = traceback.format_exc()
        print(tb)
        out = "fixed/auto"
        if "--out" in sys.argv:
            try:
                out = sys.argv[sys.argv.index("--out") + 1]
            except Exception:  # noqa: BLE001
                pass
        try:
            os.makedirs(out, exist_ok=True)
            with open(os.path.join(out, "_last_error.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(tb)
        except Exception:  # noqa: BLE001
            pass
        # 退出码保持 0，让 Actions 仍能提交 _last_error.txt 供排查
