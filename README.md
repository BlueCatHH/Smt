# Surge Module Toolkit

> 本仓库：<https://github.com/BlueCatHH/Smt> · Actions：<https://github.com/BlueCatHH/Smt/actions>

Surge 模块**验证 + 自动转换/修复**工具集：从 [son.zhiaon.top](https://son.zhiaon.top) 等渠道拿到 `.sgmodule` 后，先验证参数能不能用；不能用就自动转换（Loon/QuanX 残留语法 → Surge）。除了本地跑，还能**完全托管在 GitHub Actions 上使用（不需要自己的服务器，也不需要电脑）**。

## 最简用法：安装页（不用打开 GitHub）

打开 **<https://bluecathh.github.io/Smt/>**（Safari 分享 → 添加到主屏幕，像 App 一样用）：

1. 在 `son.zhiaon.top` 点模块的复制按钮，拿到 `.sgmodule` 链接；
2. 打开安装页，点「粘贴」→「检查并准备安装」；
3. 点「安装到 Surge」或「安装到 Egern」，系统弹窗点「打开」即可。

页面会自动匹配每天 09:40 的体检结果：

| 体检结果 | 安装页行为 |
|---|---|
| 未出现在问题清单（体检通过） | 直接安装站点原链接 |
| 在清单中且 `FIXED` | 自动换成 `fixed/auto/<slug>.fixed.sgmodule` 修复版链接 |
| 在清单中且 `FAIL` | 红字拦下，「先别装原版」，提供「提交人工处理」入口（会打开 GitHub 新建 Issue） |
| 不在当日体检名单（新上架或链接有误） | 标为「体检未收录」，按原链放行并提示无法确认 |
| 非 son.zhiaon.top 链接 | 标为「外部链接 · 未体检」，按原链接放行 |

- 页面是 `docs/index.html` 纯静态（无后端、无 Token），由 GitHub Pages 托管；`docs/status.json` 每天由 `site-watch` 自动同步并重新部署。
- 支持 `?u=<链接>` 预填，方便以后接快捷指令或书签。
- 页面只是**静态体检**（占位符 / 写死参数 / Loon·QuanX 残留），不执行模块脚本；体检之后才上架的新模块会按原链接放行，次日 09:40 才会纳入体检。

## 托管在 GitHub 上怎么用（手机即可）

仓库推送到 GitHub 后，**GitHub Actions 就是免费服务器**，三种用法任选：

| 方式 | 操作（手机 GitHub App 或网页都行） | 结果 |
|---|---|---|
| **A. 开 Issue（推荐）** | 新建 Issue，正文贴上模块链接（或 son.zhiaon.top 的 slug），一行一个，提交 | 机器人自动验证/修复，在 Issue 里回复结果表格和安装链接，并同步更新 `fixed/` |
| **B. 手动触发** | 仓库 → Actions → **Verify & fix Surge module** → Run workflow → 填链接/slug | 同上，结果显示在运行摘要里；成品在 `fixed/` 和 Artifact |
| **C. 直接改 `sources.txt`** | 打开 `sources.txt` 点铅笔，加一行链接，提交 | 提交即自动触发验证/修复并更新 `fixed/` |
| **D. 定时自动刷新** | 无需操作 | 每天 09:40（北京时间）按 `sources.txt` 重跑，作者更新脚本/模块后 `fixed/` 自动跟进 |
| **E. 全站每日自动体检（最省事）** | 无需操作 | 每天 09:40 自动检查 son.zhiaon.top **全部模块**（带缓存，只下载新增/更新过的），有问题的自动修复并发布到 `fixed/auto/`；查看 [`fixed/auto/INDEX.md`](fixed/auto/INDEX.md) —— 表里没有的模块=体检通过，表里有的直接装修复链接 |

- Issue 方式只响应仓库所有者自己发的 Issue（`github.repository_owner`），陌生人发的不跑。
- 所有成品链接固定为：`https://raw.githubusercontent.com/BlueCatHH/Smt/main/fixed/<名字>.fixed.sgmodule`，手机复制到 **Surge → 模块 → + → 从 URL 安装**即可；以后点「更新」拿新版。每个模块最近一次状态见 `fixed/status.json`。
- 结果分三档：`✅ 验证通过`（无需改）、`🔧 已自动修复`、`❌ 需人工处理`（自动修复搞不定的，输出到 `fixed/needs-manual/`，不提供安装链接）。
- 每个来源验证一次后进入 `sources.txt` 长期保留，后续定时刷新都会覆盖 `fixed/` 同名成品，**安装链接不变**。
- 每周一还会由 `scan.yml` 自动扫一遍全站，更新 `reports/latest.md`（分类 / 来源线索 / 问题模块清单）。
- **日常推荐流程**：想装 son.zhiaon.top 的某个模块 → 先扫一眼 `fixed/auto/INDEX.md`；没有它 → 直接装原链接；有它 → 装表里的修复链接。全程不需要开 Issue。

### 其他入口与边界

- **其他网站（非 son.zhiaon.top）的模块**：安装页只能提示「未体检」原链安装；要验证/转换，仍用上面的 Issue / `sources.txt` / 手动触发。
- **iOS 快捷指令（可选）**：新建快捷指令 → 加「获取剪贴板」→ 加「URL 编码」（对剪贴板文本）→ 加「打开 URL」：
  `https://github.com/BlueCatHH/Smt/issues/new?title=验证模块&body=<编码后的文本>`。
  以后复制模块链接 → 点快捷指令 → 在打开的页面点 Submit new issue，就完成提交，不用手动找页面。
- **为什么不做「粘贴进 Surge 就自动转换」**：Surge 模块安装时只会原样下载 URL，不会在手机上执行转换；Surge 脚本也拿不到「正在安装模块」的事件、不能改模块文件或自己装模块。要真正实时转换，必须有一个在线中转服务；当前用「每日预转换 + 安装页匹配」替代，免费且不依赖额外服务器/Token。
- **不推荐：Surge 里放定时脚本调 GitHub API**。可以写一个 Surge `cron` 脚本每天调 `workflow_dispatch`，但必须在模块里明文存 GitHub Token（谁拿到模块/设备就能拿去用），而且 GitHub 自己的定时已经覆盖了这个需求，所以没做。

## 本地用法（可选）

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

# 6) 与 Actions 相同的机器人逻辑（本地模拟 Issue/手动触发）
python fix_bot.py --sources-file sources.txt --out fixed \
  --base-url https://raw.githubusercontent.com/<你>/<仓库>/main \
  --from-file new_sources.txt --comment-out comment.md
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

## 自动修复（`auto.py` / `fix_bot.py`）做了什么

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
├── auto.py                  # 本地：验证 + 自动修复入口
├── auto_site_fix.py         # 每日全站自动体检 + 自动修复（fixed/auto/）
├── fix_bot.py               # GitHub Actions：批量验证/修复 + 生成结果表格
├── scan_site.py             # son.zhiaon.top 全站扫描（分类/来源/体检）
├── sources.txt              # 长期跟踪的模块来源清单（改这里就触发自动处理）
├── surge_kit/
│   ├── verify.py            # 体检核心
│   └── convert.py           # Loon / 半成品模块 -> Surge 通用转换器
├── reports/                 # 最近一次全站扫描报告（Actions 自动更新）
├── fixed/                   # 成品模块（Actions 自动更新，raw 链接可直接安装）
│   ├── status.json          # 每个来源最近一次状态
│   ├── needs-manual/        # 需人工处理的半成品
│   └── auto/                # 全站每日自动体检产物
│       ├── INDEX.md         # 有问题的模块清单 + 修复安装链接
│       ├── status.json
│       ├── *.fixed.sgmodule
│       └── needs-manual/    # 自动修不了、留给人工
└── .github/workflows/
    ├── fix.yml              # Issue / 手动 / 改 sources.txt / 每日定时 → 验证修复
    ├── site-watch.yml       # 每日 09:40 全站体检 + 自动修复（带缓存）
    └── scan.yml             # 每周一全站扫描 → 更新 reports/
```

## 已发现并自动修复的模块

- `applenewsbilingual`（Hey News！）：占位符双花括号 `{{繁体中文}}` → `{{{繁体中文}}}`
- `vidhub-user-agent`（VidHub 替换 UA）：`{{{https://}}}`/`{{{name}}}` → `{{{添加URL正则}}}`/`{{{添加hostname}}}`
- `interface-info-normal` / `interface-info-ncompact`（网络接口信息）：写死的 `icon=...&icon-color=...&STYLE=...` → 占位符，并把默认 `STYLE` 对齐当前值

## 局限

- 来源线索只根据文件里的残留语法、脚本链接、文字声明推断；**无痕迹 ≠ 原生 Surge**，也可能是转换很干净。
- 未声明的占位符/缺默认值的参数无法确定原意，工具只报错不猜。
- 仅做静态体检，不实际联网执行模块里的脚本（安全）。
- GitHub 免费仓库的定时任务如果 60 天没有任何仓库活动可能被自动停用，届时到 Actions 页面点一下 Enable 即可。
