# son.zhiaon.top 模块扫描报告

生成时间：2026-12-19 14:14；数据源：<https://son.zhiaon.top/data/modules.json>

## 总览
- 模块总数：**1499**
- 参数相关检查：83 个模块带参数声明或使用
- 有 ERROR 的模块：**14**
- 仅有 WARN 的模块：76

## 站点分类分布

| 分类 | 数量 |
|---|---|
| 广告拦截 | 982 |
| 网络工具 | 174 |
| 脚本增强 | 110 |
| Apple 服务 | 78 |
| 流媒体 | 63 |
| 应用解锁 | 39 |
| 字幕翻译 | 19 |
| 规则分流 | 19 |
| 应用净化 | 15 |

## 来源线索推断（Loon / QuanX）

> 只能根据文件内的残留语法、脚本链接、文字声明推断；无痕迹 ≠ 原生 Surge，也可能是转换得很干净。

| 来源线索 | 模块数 | 占比 |
|---|---|---|
| 明确 Loon 线索 | 19 | 1.3% |
| 明确 QuanX 线索 | 51 | 3.4% |
| 两者都有 | 1 | 0.1% |
| 无来源线索 | 1428 | 95.3% |

- Loon 线索 Top 作者：奶思 4，6otho (Minis 转换) 2，Hey-sayiwanna 1，devchristian1337 (Minis 转换) 1，6otho, app2smile, 001ProMax (Minis 转换) 1，Minis (移植自 6otho/Loon_tool + chxm1023/Rewrite) 1
- QuanX 线索 Top 作者：zqzess 24，奶思 4，gys619 4，@RuCu6 3，bunizao 2，BlackSpacee 2

## 问题代码统计

| 代码 | 次数 |
|---|---|
| PARAM_UNUSED | 78 |
| PARAM_SINGLE_BRACE | 13 |
| PARAM_UNDECLARED | 5 |
| PARAM_DOUBLE_BRACE | 4 |
| SCRIPT_LINE_INVALID | 4 |
| NO_NAME | 2 |
| LOON_META | 2 |
| PARAM_HARDCODED | 2 |

## 有 ERROR 的模块（14）

| 模块 | 作者 | 问题代码 | 说明 |
|---|---|---|---|
| Hey News！ (`applenewsbilingual`) | Hey-sayiwanna | PARAM_DOUBLE_BRACE | 占位符写成双花括号 {{繁体中文}}，Surge 只认三花括号 {{{繁体中文}}}；占位符写成双花括号 {{翻译引擎}}，Surge 只认三花括号 {{{翻译引擎}}}；占位符写成双花括号 {{翻译出口策略}}，Surge 只认三花括号 {{{翻译出口策略}}}；占位符写成双花括号 {{译文样式}}，Surge 只认三花括号 {{{译文样式}}} |
| 网易云音乐 (`neteasecloudmusic`) | 奶思 | PARAM_SINGLE_BRACE | 残留 Loon 风格单花括号 {PRGG}（Surge 不替换）；残留 Loon 风格单花括号 {PRRK}（Surge 不替换）；残留 Loon 风格单花括号 {PRDRD}（Surge 不替换）；残留 Loon 风格单花括号 {PRSCVPT}（Surge 不替换）；残留 Loon 风格单花括号 {PRST}（Surge 不替换）；残留 Loon 风格单花括号 {PRRR}（Surge 不替换）；残留 Loon 风格单花括号 {HMPR}（Surge 不替换）；残留 Loon 风格单花括号 {PRMST}（Surge 不替换）；残留 Loon 风格单花括号 {PRCN}（Surge 不替换 |
| 哔哩哔哩 (`bilibili-4`) | 奶思 | PARAM_SINGLE_BRACE | 残留 Loon 风格单花括号 {purifyComment}（Surge 不替换）；残留 Loon 风格单花括号 {displayUpList}（Surge 不替换） |
| AD ByeBye+ 2.x (`all-in-one-2-x`) | @hututu0 & Everyone in the community | PARAM_UNDECLARED | 使用了未声明的占位符: {{{displayUpList}}}, {{{logLevel}}}, {{{optimizeRequest}}}, {{{per_filter_video_thread}}}, {{{purifyComment}}}, {{{sponsorBlock}}} |
| AppRemoveAds (`appremoveads`) | gys619 | PARAM_SINGLE_BRACE,PARAM_UNDECLARED | 使用了未声明的占位符: {{{displayUpList}}}, {{{logLevel}}}, {{{purifyComment}}}, {{{sponsorBlock}}}；残留 Loon 风格单花括号 {purifyComment}（Surge 不替换）；残留 Loon 风格单花括号 {displayUpList}（Surge 不替换） |
| Chipper 取得入金地址 (`chipper-usdt`) | Black-Magic-Lab | SCRIPT_LINE_INVALID | 脚本行缺少 type= 或 script-path=: [Chipper]取得 USDT 入金地址 = script-path=https://kinta.ma/surge/scripts/chipper_usdt_ |
| Ozan 偽造 UUID (`ozan-fake-uuid`) | Black-Magic-Lab | SCRIPT_LINE_INVALID | 脚本行缺少 type= 或 script-path=: [Ozan]設定新裝置UUID = script-path=https://kinta.ma/surge/scripts/ozan_set_uuid.js |
| 麥當勞取得 token (`mcdonalds-token`) | Black-Magic-Lab | SCRIPT_LINE_INVALID | 脚本行缺少 type= 或 script-path=: [麥當勞]手動設定token = script-path=https://kinta.ma/surge/scripts/mcdonalds_set_token. |
| 蝦蝦果園自動搶種子 (`shopee-auto-crop`) | Black-Magic-Lab | SCRIPT_LINE_INVALID | 脚本行缺少 type= 或 script-path=: [蝦蝦果園]設定搶種子名稱 = script-path=https://kinta.ma/surge/scripts/shopee_set_auto_crop_ |
| VidHub替换user-agent (`vidhub-user-agent`) | anyehttp | PARAM_UNDECLARED | 使用了未声明的占位符: {{{https://}}}, {{{name}}} |
| YouTube去广告 (`youtubead`) | Maasea | PARAM_UNDECLARED | 使用了未声明的占位符: {{{启用调试模式}}}, {{{字幕翻译语言}}}, {{{屏蔽上传按钮}}}, {{{屏蔽选段按钮}}}, {{{歌词翻译语言}}}, {{{脚本执行引擎}}} |
| 网络接口信息 (`interface-info-ncompact`) | @xream https://t.me/zhetengsha | PARAM_HARDCODED | 参数 STYLE 在 argument 里被写死为 'ncompact'，改参数不会生效 |
| 流媒体解锁检测 (`stream-all`) | Rabbit-Spec | PARAM_UNDECLARED | 使用了未声明的占位符: {{{UPDATE_INTERVAL}}} |
| 网络接口信息 (`interface-info-normal`) | @xream https://t.me/zhetengsha | PARAM_HARDCODED | 参数 STYLE 在 argument 里被写死为 'normal'，改参数不会生效 |

## 仅有 WARN 的模块（76，多为声明了没用到的参数）

- 转转 (`zhuanzhuan`, 奶思)：声明了但模块里没用到（开关无效/摆设）: vrvr_enable
- 知乎 (`zhihu-2`, 奶思)：声明了但模块里没用到（开关无效/摆设）: vihu_enable
- 掌上公交 (`zhangshanggongjiao`, 奶思)：声明了但模块里没用到（开关无效/摆设）: vhuhgsjn_enable
- 中国国际航空 (`airchina`, 奶思)：声明了但模块里没用到（开关无效/摆设）: vsgogojihhks_enable
- 优酷 (`youku`, 奶思)：声明了但模块里没用到（开关无效/摆设）: yzku_enable
- 悠洗APP (`youxiapp`, 奶思)：声明了但模块里没用到（开关无效/摆设）: yzxiapp_enable
- Youtube (Music) Enhance (`youtube-3`, 奶思)：声明了但模块里没用到（开关无效/摆设）: youtube_enable
- 小米商城 (`xiaomimall`, 奶思)：声明了但模块里没用到（开关无效/摆设）: xnmiuhig_enable
- 小红书 (`xiaohongshu`, 奶思)：声明了但模块里没用到（开关无效/摆设）: xhs_enable
- 小兔充充 (`xiaotuchongchong`, 奶思)：声明了但模块里没用到（开关无效/摆设）: xntuisis_enable
- 小芒 (`xiaomang`, 奶思)：声明了但模块里没用到（开关无效/摆设）: xnmh_enable
- 香蕉是一种水果 (`bananaisafruit`, 奶思)：声明了但模块里没用到（开关无效/摆设）: xljnuiyivsuvgo_enable
- 温尼伯站 (`winnipegstation`, 奶思)：声明了但模块里没用到（开关无效/摆设）: wfnibovj_enable
- 微信解除链接限制 (`wechatunlocklinkrestrict`, 奶思)：声明了但模块里没用到（开关无效/摆设）: lmjpxmvi_enable
- 网易有道词典 (`neteaseyoudaodictionary`, 奶思)：声明了但模块里没用到（开关无效/摆设）: whyiyzdccidm_enable
- vgTime (`vgtime`, 奶思)：声明了但模块里没用到（开关无效/摆设）: vgtime_enable
- 腾讯新闻 (`tencentnews`, 奶思)：声明了但模块里没用到（开关无效/摆设）: tgxyxbwf_enable
- 淘宝 (`taobao-2`, 奶思)：声明了但模块里没用到（开关无效/摆设）: tcbc_enable
- 苏打校园APP (`sudaxiaoyuanapp`, 奶思)：声明了但模块里没用到（开关无效/摆设）: sudaxnyr_enable
- Soul (`soul`, 奶思)：声明了但模块里没用到（开关无效/摆设）: soul_enable
- 什么值得买 (`smzdm-2`, 奶思)：声明了但模块里没用到（开关无效/摆设）: smzdm_enable
- 人人视频 (`renrenvideo`, 奶思)：声明了但模块里没用到（开关无效/摆设）: rfrfuipk_enable
- Reddit (`reddit`, 奶思)：声明了但模块里没用到（开关无效/摆设）: reddit_enable
- 去哒 (`quda`, 奶思)：声明了但模块里没用到（开关无效/摆设）: quda_enable
- 前程无忧 51Job (`51job`, 奶思)：声明了但模块里没用到（开关无效/摆设）: 51job_enable
- 朴朴超市 (`pupusupermarket`, 奶思)：声明了但模块里没用到（开关无效/摆设）: pupuicui_enable
- 美柚 (`meiyou`, 奶思)：声明了但模块里没用到（开关无效/摆设）: meiyou_enable
- 芒果TV (`mangotv`, 奶思)：声明了但模块里没用到（开关无效/摆设）: mhgotv_enable
- 脉脉 (`maimai`, 奶思)：声明了但模块里没用到（开关无效/摆设）: mdmd_enable
- 买单吧 (`maidanba`, 奶思)：声明了但模块里没用到（开关无效/摆设）: mddjba_enable
- 马蜂窝 (`mafengwo`, 奶思)：声明了但模块里没用到（开关无效/摆设）: mafgwo_enable
- 旅途随身听 (`lvtusuishenting`, 奶思)：声明了但模块里没用到（开关无效/摆设）: lvtusvuftk_enable
- 罗森点点 (`luosendiandian`, 奶思)：声明了但模块里没用到（开关无效/摆设）: lawson_enable
- 夸克 (`quark`, 奶思)：声明了但模块里没用到（开关无效/摆设）: kxke_enable
- 酷我音乐 (`kuwomusic`, 奶思)：声明了但模块里没用到（开关无效/摆设）: kuwoybyt_enable
- Keep (`keep-2`, 奶思)：声明了但模块里没用到（开关无效/摆设）: keep_enable
- 酷安 (`coolapk-2`, 奶思)：声明了但模块里没用到（开关无效/摆设）: kuan_enable
- 快手联盟,优量汇,穿山甲「广告联盟」 (`adalliance`, 奶思)：声明了但模块里没用到（开关无效/摆设）: glgclmmg_enable
- 京喜 (`jingxi`, 奶思)：声明了但模块里没用到（开关无效/摆设）: jkxi_enable
- 京东 (`jd-com`, 奶思)：声明了但模块里没用到（开关无效/摆设）: jkds_enable
- 建行生活 (`ccblife`, 奶思)：声明了但模块里没用到（开关无效/摆设）: jhsh_enable
- IT之家 (`ithome`, 奶思)：声明了但模块里没用到（开关无效/摆设）: itzj_enable
- 汇付天下 (`huifuworld`, 奶思)：声明了但模块里没用到（开关无效/摆设）: hftx_enable
- 盒马 (`hema`, 奶思)：声明了但模块里没用到（开关无效/摆设）: hema_enable
- 航旅纵横 (`hanglvzongheng`, 奶思)：声明了但模块里没用到（开关无效/摆设）: hlzh_enable
- 粉笔 (`fenbi`, 奶思)：声明了但模块里没用到（开关无效/摆设）: ffbi_enable
- 飞客茶馆 (`feikechaguan`, 奶思)：声明了但模块里没用到（开关无效/摆设）: fwke_enable
- 动画疯 (`donghuafeng`, 奶思)：声明了但模块里没用到（开关无效/摆设）: dshxfg_enable
- 叮咚买菜 (`dingdongmaicai`, 奶思)：声明了但模块里没用到（开关无效/摆设）: ddmc_enable
- 电影猎手 (`dianyinglieshou`, 奶思)：声明了但模块里没用到（开关无效/摆设）: dyls_enable
- 大众点评 (`dianping`, 奶思)：声明了但模块里没用到（开关无效/摆设）: davsdmpk_enable
- 滴滴出行 (`didichuxing`, 奶思)：声明了但模块里没用到（开关无效/摆设）: didiiuxk_enable
- 菜鸟裹裹 (`cainiaoguoguo`, 奶思)：声明了但模块里没用到（开关无效/摆设）: cdnngogo_enable
- 薄荷健康 (`bohehealth`, 奶思)：声明了但模块里没用到（开关无效/摆设）: bohejmkh_enable
- Blued (`blued-2`, 奶思)：声明了但模块里没用到（开关无效/摆设）: blued_enable
- 哔哩哔哩漫画 (`bilibilicomics`, 奶思)：声明了但模块里没用到（开关无效/摆设）: bilimanhua_enable
- 百度地图 (`baidumaps`, 奶思)：声明了但模块里没用到（开关无效/摆设）: bdduditu_enable
- 爱奇艺 (`iqiyi`, 奶思)：声明了但模块里没用到（开关无效/摆设）: aiqiyi_enable
- 阿里云盘 (`alibabaclouddrive`, 奶思)：声明了但模块里没用到（开关无效/摆设）: alyp_enable
- 阿里巴巴 (`alibaba`, 奶思)：声明了但模块里没用到（开关无效/摆设）: albb_enable
- ...（其余 16 个见 JSON）

## 修复

```bash
python auto.py --slug <slug> --out fixed/     # 自动验证 + 修复单个模块
python auto.py <URL或文件>                     # 本地文件 / 任意链接
```
