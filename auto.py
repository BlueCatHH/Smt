#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""体检 + 自动修复入口：验证模块参数是否可用，不能用的自动修复（验证→转换/修参数→复检）。

用法:
    python auto.py <文件.sgmodule | URL> ...
    python auto.py --slug heyniews            # 从 son.zhiaon.top 按 slug 取模块
    python auto.py --slug applenewsbilingual --out fixed/

输入支持:
    - 本地 .sgmodule / Loon .plugin
    - https://... 模块链接
    - --slug xxx  等价于 https://son.zhiaon.top/m/xxx.sgmodule
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

from surge_kit import convert as to_surge
from surge_kit.verify import (DOH_HOSTS, _IPV4_RE, _IPV6_RE, check, declared_args,
                              host_ip_split, load_text)

SON_BASE = "https://son.zhiaon.top/m/%s.sgmodule"
_PLACEHOLDER = re.compile(r"\{\{\{[^{}]*\}\}\}")


def _unquote(s: str) -> str:
    s = (s or "").strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    return s


def _quote_like(orig: str, val: str) -> str:
    orig = (orig or "").strip()
    if orig.startswith('"'):
        return '"%s"' % val
    if orig.startswith("'"):
        return "'%s'" % val
    if "," in val or " " in val:
        return '"%s"' % val
    return val


def set_defaults(text: str, updates: dict) -> str:
    """更新 #!arguments 里的默认值（保持原顺序）"""
    if not updates:
        return text
    lines = text.splitlines()
    for idx, ln in enumerate(lines):
        m = re.match(r"^(\s*#!arguments\s*=\s*)(.+)$", ln)
        if not m:
            continue
        prefix, body = m.group(1), m.group(2)
        from surge_kit.verify import split_kv
        parts = split_kv(body)
        new_parts = []
        for part in parts:
            if ":" in part:
                k, v = part.split(":", 1)
                if k.strip() in updates:
                    new_val = _quote_like(v, str(updates[k.strip()]))
                    part = "%s:%s" % (k, new_val)
            new_parts.append(part)
        lines[idx] = prefix + ",".join(new_parts)
        break
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def repair_argument_value(value: str, defs):
    """修复 argument="..." 里的参数写法。返回 (新值, 改动列表, 需要更新的默认值)"""
    D = dict(defs)
    upper = {k.upper(): k for k in D}
    changes, updates = [], {}
    v = value.strip()

    # 1) 双花括号 {{key}} -> {{{key}}}（仅当 key 已声明）
    def dbl(m):
        k = m.group(1).strip()
        if k in D:
            changes.append("{{%s}} -> {{{%s}}}" % (k, k))
            return "{{{%s}}}" % k
        return m.group(0)
    v = re.sub(r"(?<!\{)\{\{\s*([^{}]+?)\s*\}\}(?!\})", dbl, v)

    # 2) 残留单花括号 {key} -> {{{key}}}（仅当 key 已声明；跳过合法三花括号）
    parts = re.split(r"(\{\{\{[^{}]*\}\}\})", v)
    for i, p in enumerate(parts):
        if _PLACEHOLDER.fullmatch(p or ""):
            continue
        def sgl(m):
            k = m.group(1).strip()
            if k in D:
                changes.append("{%s} -> {{{%s}}}" % (k, k))
                return "{{{%s}}}" % k
            return m.group(0)
        parts[i] = re.sub(r"(?<!\{)\{\s*([^{}]+?)\s*\}(?!\})", sgl, parts[i])
    v = "".join(parts)

    # 3) 占位符名字写成了默认值（例如 {{{https://}}} / {{{name}}}）-> 映射回声明键
    for m in list(re.finditer(r"\{\{\{\s*([^{}]+?)\s*\}\}\}", v)):
        key = m.group(1).strip()
        if key in D:
            continue
        cand = [k for k, dv in defs if _unquote(dv) == key]
        if len(cand) == 1:
            old, new = "{{{%s}}}" % key, "{{{%s}}}" % cand[0]
            if old in v:
                v = v.replace(old, new)
                changes.append("%s -> %s（默认值匹配参数名）" % (old, new))

    # 4) argument 里写死的 key=value -> key={{{key}}}
    out_pairs = []
    for pair in v.split("&"):
        m = re.match(r"^([^=]+)=(.*)$", pair.strip())
        if not m:
            out_pairs.append(pair)
            continue
        k, raw_val = m.group(1).strip(), m.group(2)
        if "{{" in raw_val:
            out_pairs.append(pair)
            continue
        bare = _unquote(raw_val)
        target = None
        if k in D:
            target = k
        elif k.upper() in upper:
            target = upper[k.upper()]
        else:
            cand = [dk for dk, dv in defs
                    if _unquote(dv) == bare and len(bare) >= 2
                    and bare.lower() not in ("true", "false", "0", "1", "yes", "no")]
            if len(cand) == 1:
                target = cand[0]
        if target:
            if bare != _unquote(D[target]):
                updates[target] = bare  # 保留当前实际效果，把声明的默认值对齐
            changes.append("%s=%s -> %s={{{%s}}}" % (k, raw_val, k, target))
            out_pairs.append("%s={{{%s}}}" % (k, target))
        else:
            out_pairs.append(pair)
    v = "&".join(out_pairs)
    return v, changes, updates


def repair_params(text: str):
    defs = declared_args(text)
    if not defs:
        return text, []
    changes, updates = [], {}

    def repl(m):
        new_v, ch, upd = repair_argument_value(m.group(1), defs)
        changes.extend(ch)
        updates.update(upd)
        return 'argument="%s"' % new_v

    new_text = re.sub(r'argument\s*=\s*"([^"]*)"', repl, text)
    new_text = set_defaults(new_text, updates)

    # 占位符名字写成默认值（可能出现在 argument 之外，如 pattern=/hostname）-> 映射回声明键
    declared = {k for k, _ in defs}
    for m in re.finditer(r"\{\{\{\s*([^{}]+?)\s*\}\}\}", new_text):
        key = m.group(1).strip()
        if key in declared:
            continue
        cand = [k for k, dv in defs if _unquote(dv) == key]
        if len(cand) == 1:
            old, new = "{{{%s}}}" % key, "{{{%s}}}" % cand[0]
            if old in new_text:
                new_text = new_text.replace(old, new)
                changes.append("%s -> %s（默认值匹配参数名）" % (old, new))
    return new_text, changes


_LOON_HDR = re.compile(
    r"^(?P<pat>.+?)\s+url\s+(?P<dir>request|response)-header\b.*?"
    r"\b(?:request|response)-header\s+\$\d+(?P<hdr>[A-Za-z0-9-]+):\s*(?P<val>.*?)\$\d+\s*$"
)


def fix_loon_url_header(text: str):
    """把 [URL Rewrite] 里 Loon 的 url request-header/response-header 行搬到 [Header Rewrite]"""
    lines = text.splitlines()
    sec = None
    out, moved, dropped = [], [], 0
    for ln in lines:
        m = re.match(r"^\s*\[([^\]]+)\]\s*$", ln)
        if m:
            sec = m.group(1).strip().lower()
            out.append(ln)
            continue
        if sec == "url rewrite" and not ln.lstrip().startswith("#") and re.search(
                r"(?i)\surl\s+(?:request|response)-header\b", ln):
            mm = _LOON_HDR.match(ln.strip())
            if mm:
                moved.append("http-%s %s header-replace %s %s" % (
                    mm.group("dir"), mm.group("pat"), mm.group("hdr"), mm.group("val")))
            else:
                dropped += 1
            continue
        out.append(ln)

    changes = []
    if moved:
        changes.append("Loon url request-header/response-header -> Surge [Header Rewrite]（%d 条）" % len(moved))
    if dropped:
        changes.append("删除无法转换的 Loon 头部重写行（%d 条）" % dropped)
    if not (moved or dropped):
        return text, changes

    # 插入到 [Header Rewrite] 段末尾；没有该段就新建，放在 [Script]/[MITM] 之前
    idx = None
    for i, ln in enumerate(out):
        if re.match(r"^\s*\[Header Rewrite\]\s*$", ln, re.I):
            idx = i
            break
    if idx is not None:
        end = len(out)
        for j in range(idx + 1, len(out)):
            if re.match(r"^\s*\[[^\]]+\]\s*$", out[j]):
                end = j
                break
        # 跳过段尾空行，插在最后一个非空行后
        while end > idx + 1 and not out[end - 1].strip():
            end -= 1
        out[end:end] = moved
    else:
        ins = len(out)
        for j, ln in enumerate(out):
            if re.match(r"^\s*\[(Script|MITM)\]\s*$", ln, re.I):
                ins = j
                break
        block = ["", "[Header Rewrite]"] + moved
        out[ins:ins] = block
    return "\n".join(out) + ("\n" if text.endswith("\n") else ""), changes


def fix_doh_host_ipv6(text: str):
    """移除 DoH 服务器 Host 映射里的 IPv6 地址（保留 IPv4），避免无 IPv6 网络反复 No route to host"""
    lines = text.splitlines()
    sec = None
    changed_hosts = []
    out = []
    for ln in lines:
        m = re.match(r"^\s*\[([^\]]+)\]\s*$", ln)
        if m:
            sec = m.group(1).strip().lower()
            out.append(ln)
            continue
        if sec == "host" and not ln.lstrip().startswith("#") and "=" in ln:
            key, val = ln.split("=", 1)
            k = key.strip()
            if k in DOH_HOSTS:
                addrs, comment = host_ip_split(val)
                v4 = [a for a in addrs if _IPV4_RE.match(a)]
                v6 = [a for a in addrs if _IPV6_RE.match(a)]
                if v4 and v6:
                    new_val = " " + ", ".join(v4)
                    if comment is not None:
                        new_val += " // " + comment.strip()
                    out.append("%s=%s" % (key, new_val))
                    changed_hosts.append(k)
                    continue
        out.append(ln)
    changes = []
    if changed_hosts:
        changes.append("DoH Host 映射移除 IPv6 地址（%s）" % ", ".join(changed_hosts))
    return "\n".join(out) + ("\n" if text.endswith("\n") else ""), changes


def process(text: str):
    """返回 (修复后的文本, 改动说明列表, 原始issues, 修复后issues)"""
    issues0 = check(text)
    changes = []

    # 有 Loon/QX 结构性残留时先跑通用转换
    if any(i.code in ("LOON_SECTION", "LOON_SCRIPT_LINE", "QX_SECTION", "QX_SCRIPT_ACTION") for i in issues0):
        conv, _rep = to_surge.convert(text)
        if conv != text:
            text = conv
            changes.append("Loon/QuanX -> Surge 结构转换")

    if any(i.code == "LOON_URL_HEADER" for i in issues0):
        text, ch = fix_loon_url_header(text)
        changes.extend(ch)
    if any(i.code == "DOH_HOST_IPV6" for i in issues0):
        text, ch = fix_doh_host_ipv6(text)
        changes.extend(ch)

    text, ch = repair_params(text)
    changes.extend(ch)

    issues1 = check(text)
    return text, changes, issues0, issues1


def main():
    ap = argparse.ArgumentParser(description="Surge 模块体检 + 自动修复")
    ap.add_argument("inputs", nargs="*", help="本地路径或 URL")
    ap.add_argument("--slug", action="append", default=[], help="son.zhiaon.top 模块 slug（可多次）")
    ap.add_argument("--out", default="fixed", help="修复文件输出目录（默认 fixed/）")
    ap.add_argument("--from-report", default=None, help="读取 scan_site 生成的 JSON 报告，批量处理其中全部 ERROR 模块")
    args = ap.parse_args()

    if args.from_report:
        rep = json.load(open(args.from_report, encoding="utf-8"))
        args.slug += [e["slug"] for e in rep.get("errors", [])]

    srcs = list(args.inputs) + [(n, SON_BASE % n) for n in args.slug]
    if not srcs:
        ap.error("请提供文件/URL，或用 --slug 指定 son.zhiaon.top 模块")

    os.makedirs(args.out, exist_ok=True)
    any_fail = False
    for item in srcs:
        if isinstance(item, tuple):
            slug, src = item
            base = slug
        else:
            src = item
            base = re.sub(r"\.(sgmodule|plugin|conf|txt)$", "", os.path.basename(re.sub(r"[?#].*$", "", src)))
            if base in ("", "index"):
                m = re.search(r"/m/([^/?#]+)\.sgmodule", src)
                if m:
                    base = m.group(1)

        try:
            text = load_text(src)
        except Exception as e:
            print("[SKIP] %s 下载/读取失败: %s" % (src, e))
            any_fail = True
            continue

        new_text, changes, issues0, issues1 = process(text)
        err0 = [i for i in issues0 if i.level == "ERROR"]
        err1 = [i for i in issues1 if i.level == "ERROR"]
        warn1 = [i for i in issues1 if i.level == "WARN"]

        print("=" * 70)
        print("输入:", src)
        print("初检:", "PASS" if not err0 else "FAIL(%d ERROR)" % len(err0))
        for i in issues0:
            print("   [%s] %s" % (i.level, i.message))

        if changes:
            print("自动修复 %d 处:" % len(changes))
            for c in changes:
                print("   -", c)
        else:
            print("自动修复: 无可自动修复项")

        if err1:
            print("复检: 仍有 %d 个 ERROR（需人工处理）:" % len(err1))
            for i in issues1:
                print("   [%s] %s" % (i.level, i.message))
        else:
            print("复检: PASS" + ("（WARN %d）" % len(warn1) if warn1 else ""))

        if changes:
            out_path = os.path.join(args.out, base + ".fixed.sgmodule")
            with open(out_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(new_text)
            print("已保存:", out_path)
        else:
            print("无需改写文件")

        if err1:
            any_fail = True

    sys.exit(1 if any_fail else 0)


if __name__ == "__main__":
    main()
