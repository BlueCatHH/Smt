# Surge Module Toolkit

Surge 模块**验证 + 自动转换/修复**工具集：从 [son.zhiaon.top](https://son.zhiaon.top) 等渠道拿到 `.sgmodule` 后，先验证参数能不能用；不能用就自动转换（Loon/QuanX 残留语法 → Surge），并把整站扫描报告 commit 到 `reports/`。

## 功能和用法

```bash
# 1) 验证单个模块（本地文件 / URL 都可以）
python surge_kit/verify.py "https://son.zhiaon.top/m/applenewsbilingual.sgmodule"

# 2) 验证 + 自动修复（从 son.zhiaon.top 按 slug 获取）
python auto.py --slug applenewsbilingual
python auto.py --slug vidhub-user-agent --slug interface-info-normal --out fixed/

# 3) 任意链接或本地文件（也支持 Loon .plugin 直接转 .sgmodule）
python auto.py "https://example.com/xxx.sgmodule"
python auto.py ./Taobao.plugin --out fixed/

# 4) 批量处理扫描报告里的全部 ERROR 模块
python scan_site.py
python auto.py --from-report reports/latest.json --out fixed/

# 5) 全站扫描：分类分布 / 来源线索（Loon 或 QuanX）/ 参数体检
python scan_site.py                 # 输出 reports/latest.md + reports/latest.json
python scan_site.py --refresh       # 忽略缓存重新下载全部模块
```

## 体检会查什么（`surge_kit/verify.py`）

| 代码 | 级别 | 含义 |
|---|---|---|
| `PARAM_DOUBLE_BRACE` | ERROR | 占位符写成 `{{key}}`（Surge 只认 `{{{key}}}`） |
| `PARAM_SINGLE_BRACE` | ERROR | 残留 Loon 单花括号 `{key}` |
| `PARAM_UNDECLARED` | ERROR | 用了 `{{{key}}}` 但 `#!arguments` 没声明 |
| `PARAM_HARDCODED` | ERROR | 参数在 `argument=` 里被写死（改参数不生效） |
| `PARAM_UNUSED` | WARN | 声明了但模块里没用到（摆设开关） |
| `LOON_SECTION` / `LOON_SCRIPT_LINE` | ERROR | Loon 的 `[Argument]`/`[Rewrite]`/`http-response 正则 script-path=...` 写法残留 |
| `QX_SECTION` / `QX_SCRIPT_ACTION` | ERROR | Quantumult X 的 `[rewrite_local]`、`script-response-body` 写法残留 |
| `SCRIPT_LINE_INVALID` | ERROR | `[Script]` 行缺 `type=` 或 `script-path=` |
| `LOON_META` / `NO_NAME` | WARN | 残留 `#!loon_version` / 缺 `#!name` |

## 自动修复（`auto.py`）做了什么

1. **结构性转换**：检测到 Loon/QuanX 残留时，调用 `surge_kit/convert.py`：
   - Loon `[Argument]` → `#!arguments=key:default,...`
   - `argument=[{k1},{k2}]` / `argument="k=写死值&..."` → `argument="k={{{k}}}"`
   - `%key%` → `{{{key}}}`
   - Loon `[Script]` 行（`http-response 正则 script-path=... tag=名字`）→ `名字 = type=..., pattern=..., ...`
   - Loon `[Rewrite]` → `[URL Rewrite]` / `[Header Rewrite]` / `[Map Local]`（`reject-dict` → 返回 `{}`）
   - `[Mitm]` → `[MITM]` 且 `hostname` 自动补 `%APPEND%`
2. **参数修复**：
   - `{{key}}` → `{{{key}}}`，`{key}` → `{{{key}}}`（仅当 `key` 已声明）
   - `{{{默认值}}}`（占位符名写成了默认值，如 `{{{https://}}}`）→ 映射回对应声明键
   - `argument` 里写死的 `key=value` → `key={{{key}}}`（按参数名大小写不敏感、或默认值唯一匹配；若写死值与原声明默认值不同，会把声明的默认值对齐为当前实际值，保持原有行为）
3. 修复后**复检**；仍有 ERROR 会明确列出（例如使用了未声明的占位符、缺少原始默认值时，不瞎猜，留给人工补）。

## 目录结构

```
├── auto.py                  # 验证 + 自动修复入口
├── scan_site.py             # son.zhiaon.top 全站扫描（分类/来源/体检）
├── surge_kit/
│   ├── verify.py            # 体检核心
│   └── convert.py           # Loon / 半成品模块 -> Surge 通用转换器
├── reports/                 # 最近一次全站扫描报告（GitHub Actions 自动更新）
├── fixed/                   # 已自动修复的模块产物
└── .github/workflows/scan.yml  # 每周自动扫描并提交报告
```

## 已发现并自动修复的模块

- `applenewsbilingual`（Hey News！）：占位符双花括号 `{{繁体中文}}` → `{{{繁体中文}}}`
- `vidhub-user-agent`（VidHub 替换 UA）：`{{{https://}}}`/`{{{name}}}` → `{{{添加URL正则}}}`/`{{{添加hostname}}}`
- `interface-info-normal` / `interface-info-ncompact`（网络接口信息）：写死的 `icon=...&icon-color=...&STYLE=...` → 占位符，并把默认 `STYLE` 对齐当前值

> 转换后可安装的文件在 `fixed/` 下（通过任意静态托管/局域网 URL 安装，或自行复制到 Surge 配置目录作为本地模块）。

## 局限

- 来源线索只根据文件里的残留语法、脚本链接、文字声明推断；**无痕迹 ≠ 原生 Surge**，也可能是转换很干净。
- 未声明的占位符/缺默认值的参数无法确定原意，工具只报错不猜。
- 仅做静态体检，不实际联网执行脚本。
