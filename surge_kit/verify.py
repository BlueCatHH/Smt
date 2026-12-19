#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Surge 模块体检：解码参数声明与占位符是否匹配，是否存在 Loon / QuanX 残留语法。

用法:
    python surge_kit/verify.py <文件路径或URL>
退出码: 0 = 无 ERROR（可能带 WARN），1 = 有 ERROR
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from dataclasses import dataclass, asdict


@dataclass
class Issue:
    level: str   # ERROR | WARN
    code: str
    message: str


# ---------------- 基础解析 ----------------

def split_kv(s: str):
    """按逗号切分，但忽略引号与 [] {} () 内部的逗号"""
    parts, buf, depth, quote = [], "", 0, None
    for ch in s:
        if quote:
            buf += ch
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            buf += ch
            continue
        if ch in "[{(":
            depth += 1
        elif ch in "]})":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append(buf.strip())
            buf = ""
        else:
            buf += ch
    if buf.strip():
        parts.append(buf.strip())
    return [p for p in parts if p]


def split_sections(text: str):
    """返回 (header_lines, [(section_name, lines), ...])"""
    header, sections = [], []
    cur, lines = None, []
    for ln in text.splitlines():
        m = re.match(r"^\s*\[([^\]]+)\]\s*$", ln)
        if m:
            if cur is not None:
                sections.append((cur, lines))
            cur, lines = m.group(1).strip(), []
        elif cur is None:
            header.append(ln)
        else:
            lines.append(ln)
    if cur is not None:
        sections.append((cur, lines))
    return header, sections


def declared_args(text: str):
    """解析 #!arguments 声明，返回 [(key, default), ...]"""
    out = []
    for ln in text.splitlines():
        if re.match(r"^\s*\[", ln):
            break
        m = re.match(r"^\s*#!arguments\s*=\s*(.+)$", ln)
        if not m:
            continue
        for part in split_kv(m.group(1)):
            if ":" in part:
                k, v = part.split(":", 1)
            else:
                k, v = part, ""
            k = k.strip().strip("\"'")
            if k:
                out.append((k, v.strip()))
    return out


def arg_values(text: str):
    """提取所有 argument= 的值（兼容带引号与不带引号两种写法）"""
    vals = re.findall(r'argument\s*=\s*"([^"]*)"', text)
    for m in re.finditer(r'argument\s*=\s*([^\s,]+)', text):
        if not m.group(1).startswith('"'):
            vals.append(m.group(1))
    return vals


# 加密 DNS 服务器的 Host 映射（只允许这些主机名做 IPv6 清理检查）
DOH_HOSTS = {
    "dns.alidns.com", "dns.google", "dns64.dns.google", "cloudflare-dns.com",
    "1dot1dot1dot1.cloudflare-dns.com", "one.one.one.one", "doh.pub", "dot.pub",
    "doh.360.cn", "dot.360.cn", "dns.twnic.tw", "ordns.he.net", "dns.quad9.net",
    "doh.dns.apple.com",
}
_IPV4_RE = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")
_IPV6_RE = re.compile(r"^(?=[0-9a-fA-F:]*:[0-9a-fA-F:]*:)[0-9a-fA-F:]+$")


def host_ip_split(value: str):
    """拆分 Host 行等号右侧的地址与 // 注释，返回 (地址列表, 注释)"""
    body = value.split("//", 1)
    addrs = [a.strip() for a in body[0].split(",") if a.strip()]
    comment = body[1] if len(body) > 1 else None
    return addrs, comment


# 参数名允许中文、字母、数字、下划线、连字符
_NAME = r"[A-Za-z_\u4e00-\u9fff][A-Za-z0-9_\-\u4e00-\u9fff]*"


# ---------------- 体检 ----------------

def check(text: str):
    issues: list[Issue] = []
    # 去掉注释行做语法检查（#! 元数据另行解析）
    body = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))

    # 1) 残留语法
    if re.search(r"(?m)^\s*\[(?:Argument|Plugin|Rewrite)\]\s*$", body):
        issues.append(Issue("ERROR", "LOON_SECTION", "存在 Loon 段名 [Argument]/[Plugin]/[Rewrite]，Surge 不支持"))
    if re.search(r"(?m)^\s*(?:http-request|http-response)\s+https?://", body):
        issues.append(Issue("ERROR", "LOON_SCRIPT_LINE", "存在 Loon 脚本行写法（http-request/response 开头），应改为 name = type=..."))
    if re.search(r"(?m)^\s*#!loon_version", text):
        issues.append(Issue("WARN", "LOON_META", "残留 Loon 元数据 #!loon_version"))
    if re.search(r"(?mi)^\s*\[(?:rewrite_local|filter_local|task_local|rewrite_remote|filter_remote)\]\s*$", body):
        issues.append(Issue("ERROR", "QX_SECTION", "存在 Quantumult X 段名，Surge 不支持"))
    if re.search(r"\bscript-(?:response|request)-(?:body|header)\b", body):
        issues.append(Issue("ERROR", "QX_SCRIPT_ACTION", "存在 Quantumult X 的 script-*-body/header 写法"))

    # 2) 基础结构
    if not re.search(r"(?m)^#!name\s*=", text):
        issues.append(Issue("WARN", "NO_NAME", "缺少 #!name"))

    # 3) 参数
    defs = declared_args(text)
    D = {k for k, _ in defs}
    used = set(x.strip() for x in re.findall(r"\{\{\{\s*([^{}]+?)\s*\}\}\}", body))

    undeclared = sorted(used - D)
    if undeclared:
        issues.append(Issue("ERROR", "PARAM_UNDECLARED",
                            "使用了未声明的占位符: " + ", ".join("{{{%s}}}" % k for k in undeclared)))

    unused = sorted(D - used)
    if unused:
        issues.append(Issue("WARN", "PARAM_UNUSED", "声明了但模块里没用到（开关无效/摆设）: " + ", ".join(unused)))

    for v in arg_values(body):
        core = re.sub(r"\{\{\{[^{}]*\}\}\}", "", v)

        for m in re.finditer(r"(?<!\{)\{\{\s*(%s)\s*\}\}(?!\})" % _NAME, v):
            issues.append(Issue("ERROR", "PARAM_DOUBLE_BRACE",
                                "占位符写成双花括号 {{%s}}，Surge 只认三花括号 {{{%s}}}" % (m.group(1), m.group(1))))
        for m in re.finditer(r"(?<!\{)\{\s*(%s)\s*\}(?!\})" % _NAME, core):
            issues.append(Issue("ERROR", "PARAM_SINGLE_BRACE",
                                "残留 Loon 风格单花括号 {%s}（Surge 不替换）" % m.group(1)))

        for pair in v.split("&"):
            mm = re.match(r"^([^=]+)=(.*)$", pair.strip())
            if not mm:
                continue
            k, val = mm.group(1).strip().strip("\"'"), mm.group(2)
            if k in D and "{{" not in val:
                issues.append(Issue("ERROR", "PARAM_HARDCODED",
                                    "参数 %s 在 argument 里被写死为 %r，改参数不会生效" % (k, val)))

    # 4) [Script] 行格式
    _, secs = split_sections(text)
    for name, lines in secs:
        sec = name.strip().lower()
        if sec == "script":
            for ln in lines:
                s = ln.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                norm = re.sub(r"\s*=\s*", "=", s)
                # Surge 官方文档：脚本行不写 type= 时默认按 generic（手动脚本）处理，属于合法写法
                if "script-path=" not in norm:
                    issues.append(Issue("ERROR", "SCRIPT_LINE_INVALID", "脚本行缺少 script-path=: " + s[:80]))
        elif sec == "url rewrite":
            # Loon 的 url request-header / url response-header 写在 [URL Rewrite] 里，Surge 整份模块会拒绝加载
            for ln in lines:
                s = ln.strip()
                if not s or s.startswith("#"):
                    continue
                if re.search(r"(?i)\surl\s+(?:request|response)-header\b", s):
                    issues.append(Issue("ERROR", "LOON_URL_HEADER",
                                        "URL Rewrite 中存在 Loon 写法 url request-header/response-header，Surge 不支持（应移到 [Header Rewrite]）"))
        elif sec == "host":
            # DoH 服务器主机映射同时写了 IPv4 + IPv6，在无 IPv6 的网络会反复 No route to host
            for ln in lines:
                s = ln.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                key, val = s.split("=", 1)
                key = key.strip()
                if key not in DOH_HOSTS:
                    continue
                addrs, _comment = host_ip_split(val)
                v4 = [a for a in addrs if _IPV4_RE.match(a)]
                v6 = [a for a in addrs if _IPV6_RE.match(a)]
                if v4 and v6:
                    issues.append(Issue("ERROR", "DOH_HOST_IPV6",
                                        "DoH 主机 %s 的 Host 映射同时含 IPv4 与 IPv6，无 IPv6 网络会触发 No route to host" % key))

    # 去重保序
    seen, out = set(), []
    for i in issues:
        key = (i.code, i.message)
        if key not in seen:
            seen.add(key)
            out.append(i)
    out.sort(key=lambda x: 0 if x.level == "ERROR" else 1)
    return out


def load_text(src: str) -> str:
    if re.match(r"^https?://", src, re.I):
        req = urllib.request.Request(src, headers={"User-Agent": "surge-module-kit/1.0"})
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return op.open(req, timeout=30).read().decode("utf-8", "replace")
    with open(src, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser(description="Surge 模块体检")
    ap.add_argument("src", help="本地 .sgmodule 路径或 URL")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出")
    args = ap.parse_args()

    text = load_text(args.src)
    issues = check(text)
    if args.json:
        print(json.dumps([asdict(i) for i in issues], ensure_ascii=False, indent=1))
    else:
        errs = [i for i in issues if i.level == "ERROR"]
        warns = [i for i in issues if i.level == "WARN"]
        print(("FAIL" if errs else "PASS") + "  %s  (ERROR %d, WARN %d)" % (args.src, len(errs), len(warns)))
        for i in issues:
            print("  [%s] %s: %s" % (i.level, i.code, i.message))
    sys.exit(1 if any(i.level == "ERROR" for i in issues) else 0)


if __name__ == "__main__":
    main()
