#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
module_convert.py — 把 Loon 插件 / 转换不完整的模块，自动转成 Surge 可用模块(.sgmodule)

用法:
    python module_convert.py <文件路径或URL> [-o 输出.sgmodule]

会自动处理:
  1. Loon [Argument] 段               -> Surge #!arguments=key:default
  2. argument=[{key1},{key2}] 数组形式 -> argument="key1={{{key1}}}&key2={{{key2}}}..."
  3. argument="key=value&..." 写死值    -> 已声明的 key 改成 key={{{key}}}
  4. %key% 占位符                       -> {{{key}}}
  5. Loon [Script] 行                  -> Surge 脚本行(name = type=..., pattern=..., ...)
  6. Loon [Rewrite] 段                 -> [URL Rewrite] / [Header Rewrite] / [Map Local]
  7. [Mitm]                            -> [MITM]，hostname 自动补 %APPEND%
"""
import argparse
import os
import re
import sys
import urllib.request

BOOL_KEYS = {"requires-body", "binary-body-mode"}


# ---------- 基础读取 ----------

def load_text(src):
    if re.match(r"^https?://", src, re.I):
        req = urllib.request.Request(src, headers={"User-Agent": "curl/8"})
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return op.open(req, timeout=30).read().decode("utf-8", "replace")
    with open(src, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def split_sections(text):
    header, sections = [], []
    cur_name, cur_lines = None, []
    for ln in text.splitlines():
        m = re.match(r"^\s*\[([^\]]+)\]\s*$", ln)
        if m:
            if cur_name is not None:
                sections.append((cur_name, cur_lines))
            cur_name, cur_lines = m.group(1).strip(), []
        elif cur_name is None:
            header.append(ln)
        else:
            cur_lines.append(ln)
    if cur_name is not None:
        sections.append((cur_name, cur_lines))
    return header, sections


def split_kv(s):
    """按逗号切分，但忽略 [] {} () 和引号内部的逗号"""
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


# ---------- 参数占位符 ----------

def placeholder(k):
    return "{{{" + k + "}}}"


def convert_argument_value(val, params):
    """把 argument 的值统一转成 Surge 占位符形式。返回 (新值, 涉及key列表)"""
    val = (val or "").strip()
    quote = ""
    if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
        quote, val = val[0], val[1:-1]

    keys = []
    # 1) Loon 数组形式 [{a},{b}]
    if val.startswith("[") and val.endswith("]"):
        for part in split_kv(val[1:-1]):
            k = part.strip().strip("{}").strip().strip("\"'")
            if k:
                keys.append(k)
        body = "&".join(f"{k}={placeholder(k)}" for k in keys)
        return body, keys

    # 2) key=value&key2=value2 形式
    out = []
    for p in val.split("&"):
        if "=" in p:
            k, _v = p.split("=", 1)
            k = k.strip()
            if k in params:
                keys.append(k)
                out.append(f"{k}={placeholder(k)}")
                continue
        out.append(p)
    body = "&".join(out)
    # 3) 若声明了参数但 value 里没有对应 key（很少见），按声明顺序补上
    if params and not keys:
        keys = list(params.keys())
        body = "&".join(f"{k}={placeholder(k)}" for k in keys)
    return body, keys


def fix_percent_placeholders(line, params):
    for k in params:
        line = line.replace("%" + k + "%", placeholder(k))
    return line


# ---------- Loon 段解析 ----------

def parse_loon_arguments(lines):
    params = {}
    for ln in lines:
        s = ln.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, rest = s.split("=", 1)
        k = k.strip()
        fields = split_kv(rest.strip())
        default = fields[1].strip() if len(fields) > 1 else ""
        if len(default) >= 2 and default[0] == default[-1] and default[0] in "\"'":
            default = default[1:-1]
        params[k] = default
    return params


def parse_surge_arguments(header):
    params = {}
    for ln in header:
        m = re.match(r"^\s*#!arguments\s*=\s*(.+)$", ln)
        if not m:
            continue
        for part in split_kv(m.group(1)):
            if ":" in part:
                k, v = part.split(":", 1)
            else:
                k, v = part, ""
            k = k.strip()
            if k:
                params[k] = v.strip()
    return params


# ---------- Script 行转换 ----------

def convert_loon_script_line(line, params, counter):
    m = re.match(r"^\s*(http-request|http-response)\s+(.*)$", line)
    if not m:
        return None
    kind, rest = m.group(1), m.group(2)
    idx = rest.find("script-path=")
    if idx < 0:
        return None
    pattern = rest[:idx].strip().rstrip(",")
    kv_part = rest[idx:]
    kv = {}
    for item in split_kv(kv_part):
        if "=" in item:
            k, v = item.split("=", 1)
            kv[k.strip()] = v.strip()

    script_path = kv.pop("script-path", "").strip("\"'")
    tag = kv.pop("tag", "").strip("\"'")
    name = tag or f"Script {counter}"
    if " if " in script_path:  # Loon 条件后缀，Surge 不支持
        script_path = script_path.split(" if ")[0].strip()

    arg_val, arg_keys = None, []
    if "argument" in kv:
        arg_val, arg_keys = convert_argument_value(kv.pop("argument"), params)
    elif params:
        # 脚本自己用 $argument 但 Loon 行里没写 argument：按全部参数补上
        arg_keys = list(params.keys())
        arg_val = "&".join(f"{k}={placeholder(k)}" for k in arg_keys)

    parts = [f"type={kind}", f"pattern={pattern}", f"script-path={script_path}"]
    for k, v in kv.items():
        if k in BOOL_KEYS:
            v = "1" if str(v).lower() in ("true", "1", "yes") else "0"
        parts.append(f"{k}={v}")
    if arg_val is not None:
        parts.append(f'argument="{arg_val}"')
    return f"{name} = " + ", ".join(parts), arg_keys


def convert_surge_script_line(line, params):
    keys = []

    def repl(m):
        body, ks = convert_argument_value(m.group(1), params)
        keys.extend(ks)
        return 'argument="' + body + '"'

    new = re.sub(r'argument="([^"]*)"', repl, line)
    return fix_percent_placeholders(new, params), keys


# ---------- Rewrite 转换 ----------

def convert_loon_rewrite(lines):
    url_rules, header_rules, map_local, unknown = [], [], [], []
    for raw in lines:
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        toks = s.split()
        if len(toks) < 2:
            unknown.append(s)
            continue
        pattern, action = toks[0], toks[1]

        if action in ("reject", "reject-200", "reject-img", "reject-array", "reject-tinygif"):
            url_rules.append(f"{pattern} - reject")
        elif action == "reject-dict":
            map_local.append(
                f'{pattern} data-type=text data="{{}}" status-code=200 header="Content-Type: application/json"'
            )
        elif action == "header-del":
            if len(toks) >= 3:
                for h in toks[2:]:
                    header_rules.append(f"http-request {pattern} header-del {h}")
            else:
                unknown.append(s)
        elif action in ("header-replace", "header-add"):
            if len(toks) >= 4:
                header_rules.append(" ".join(["http-request", pattern] + toks[1:]))
            else:
                unknown.append(s)
        elif action in ("302", "307"):
            if len(toks) >= 3:
                url_rules.append(f"{pattern} {toks[2]} {action}")
            else:
                unknown.append(s)
        elif len(toks) >= 3 and toks[-1] in ("302", "307"):
            url_rules.append(f"{pattern} {toks[1]} {toks[-1]}")
        else:
            unknown.append(s)
    return url_rules, header_rules, map_local, unknown


# ---------- 主转换 ----------

def convert(text):
    header, sections = split_sections(text)
    meta, meta_order = {}, []
    for ln in header:
        m = re.match(r"^\s*#!([\w-]+)\s*=\s*(.*)$", ln)
        if m:
            k, v = m.group(1), m.group(2).strip()
            if k not in meta:
                meta_order.append(k)
            meta[k] = v

    # 参数来源：Loon [Argument] 段 或 Surge #!arguments 头
    params = {}
    for name, lines in sections:
        if name.lower() == "argument":
            params.update(parse_loon_arguments(lines))
    if not params:
        params = parse_surge_arguments(header)

    report = {"params": [], "scripts": [], "url_rules": 0, "header_rules": 0, "map_local": 0, "unknown": []}

    out_meta_keys = [k for k in meta_order if k not in ("tag", "loon_version", "arguments")]
    out_lines = []
    for k in out_meta_keys:
        out_lines.append(f"#!{k} = {meta[k]}")
    if params:
        out_lines.append("#!arguments=" + ",".join(f"{k}:{v}" for k, v in params.items()))
        if "arguments-desc" not in meta:
            out_lines.append("#!arguments-desc=默认 true=开启、false=关闭；可在 Surge 模块参数中逐项修改")
        report["params"] = list(params.keys())
    out_lines.append("")

    script_counter = 0
    for name, lines in sections:
        lname = name.lower()
        if lname == "argument":
            continue  # 已转成 #!arguments
        if lname == "rewrite":
            url_rules, header_rules, map_local, unknown = convert_loon_rewrite(lines)
            report["url_rules"] += len(url_rules)
            report["header_rules"] += len(header_rules)
            report["map_local"] += len(map_local)
            report["unknown"].extend(unknown)
            if url_rules:
                out_lines.append("[URL Rewrite]")
                out_lines.extend(url_rules)
                out_lines.append("")
            if header_rules:
                out_lines.append("[Header Rewrite]")
                out_lines.extend(header_rules)
                out_lines.append("")
            if map_local:
                out_lines.append("[Map Local]")
                out_lines.extend(map_local)
                out_lines.append("")
            continue
        if lname == "script":
            out_lines.append("[Script]")
            for ln in lines:
                s = ln.strip()
                if not s:
                    continue
                if s.startswith("#"):
                    out_lines.append(ln)
                    continue
                if "=" in s and "type=" in s:  # 已经是 Surge 风格，只修参数
                    new, ks = convert_surge_script_line(ln, params)
                    out_lines.append(new)
                    report["scripts"].append({"mode": "surge", "keys": len(ks)})
                else:
                    script_counter += 1
                    res = convert_loon_script_line(ln, params, script_counter)
                    if res:
                        new, ks = res
                        out_lines.append(new)
                        report["scripts"].append({"mode": "loon->surge", "keys": len(ks)})
                    else:
                        report["unknown"].append(s)
                        out_lines.append(ln)
            out_lines.append("")
            continue
        if lname == "mitm":
            out_lines.append("[MITM]")
            for ln in lines:
                s = ln.strip()
                if not s:
                    continue
                m2 = re.match(r"^(hostname\s*=\s*)(.*)$", s)
                if m2 and "%APPEND%" not in m2.group(2) and "%INSERT%" not in m2.group(2):
                    out_lines.append(f"{m2.group(1)}%APPEND% {m2.group(2)}")
                else:
                    out_lines.append(ln)
            out_lines.append("")
            continue
        # 其他段（Rule 等）原样保留
        sec_title = "MITM" if lname == "mitm" else name
        out_lines.append(f"[{sec_title}]")
        out_lines.extend(lines)
        out_lines.append("")

    # 清理多余空行
    cleaned = []
    for ln in out_lines:
        if ln == "" and cleaned and cleaned[-1] == "":
            continue
        cleaned.append(ln)
    while cleaned and cleaned[-1] == "":
        cleaned.pop()
    return "\n".join(cleaned) + "\n", report


def main():
    ap = argparse.ArgumentParser(description="Loon 插件 / 半成品模块 -> Surge 模块转换器")
    ap.add_argument("src", help="输入文件路径或 URL")
    ap.add_argument("-o", "--output", help="输出 .sgmodule 路径（默认同目录 <名字>-surge.sgmodule）")
    args = ap.parse_args()

    text = load_text(args.src)
    out, report = convert(text)

    if args.output:
        out_path = args.output
    else:
        base = os.path.basename(re.sub(r"[?#].*$", "", args.src))
        stem = os.path.splitext(base)[0] or "module"
        out_path = os.path.join(os.path.dirname(os.path.abspath(args.src)) if os.path.isfile(args.src) else os.getcwd(),
                                stem + "-surge.sgmodule")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)

    print(f"已生成: {out_path}")
    print(f"  参数 {len(report['params'])} 个: {', '.join(report['params'][:6])}{' ...' if len(report['params']) > 6 else ''}")
    print(f"  脚本 {len(report['scripts'])} 条 (Loon转Surge {sum(1 for s in report['scripts'] if s['mode']=='loon->surge')} 条)")
    if report["url_rules"] or report["header_rules"] or report["map_local"]:
        print(f"  Rewrite: URL {report['url_rules']} 条, Header {report['header_rules']} 条, Map Local {report['map_local']} 条")
    if report["unknown"]:
        print(f"  ⚠ 未识别 {len(report['unknown'])} 条（已原样保留，需人工看）:")
        for x in report["unknown"][:10]:
            print("    -", x[:140])


if __name__ == "__main__":
    main()
