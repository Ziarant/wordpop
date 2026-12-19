# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的基本格式，版本号使用语义化版本。

## [0.1.0] - 2026-12-19

### Added

- Windows Tkinter 原生答题弹窗：目标单词 + 四个英文释义选项，作答后显示对错、中文对照、例句与下次复习时间；
- 低阶释义约束：每个词条强制 `gloss_level < level`，干扰项优先同词性、不同主题且释义等级低于目标词；
- 三套内置词库共 112 词：核心高频 40（A2 × 19、B1 × 21）、校园进阶 36（B1 × 14、B2 × 22）、高阶表达 36（B2 × 9、C1 × 21、C2 × 6）；
- 三标签设置后台：词库与难度、弹窗节奏、学习数据；支持 CEFR 多选、预设、自定义 JSON/CSV 词库导入与移除；
- SQLite 学习记录与五盒 Leitner 式间隔复习：10 分钟 / 1 天 / 3 天 / 7 天 / 14 天，到期优先、手动加练、错词回退；
- Windows 系统托盘：立即背一组、设置、暂停/继续提醒、退出；无托盘时自动降级为设置窗口；
- 可选提示音、始终置顶、右下角/居中弹窗、当前用户级登录自启；
- 50 项 `unittest`：规则、词库、出题、存储、配置、CLI、脱敏审计与 Windows 真实 Tk 冒烟测试；
- 开发者脚本：脱敏审计 `audit_public.py`、截图生成 `capture_screenshots.py`、PyInstaller 构建 `build_exe.py`；
- README、设计文档、Skills 总结、WordPop Maintainer Agent Skill、贡献指南、CI 与 Windows Release 工作流；
- 可导入示例：[JSON](examples/custom-pack.json)、[CSV](examples/custom-pack.csv)。

### Security

- 运行时不发起网络请求，不保存账号或遥测；所有用户数据保存在 `%APPDATA%\WordPop`（或 `WORDPOP_HOME`），不进入版本库；
- 自定义词库删除限制在用户词库目录，配置文件原子替换，损坏配置回退默认值；
- 文档和截图使用合成数据与脱敏路径；Git 提交使用中性仓库级身份。

### Known limitations

- EXE 尚未做代码签名；
- CEFR 与释义等级为编辑估计；
- 无云同步、语音、移动端；
- 小规模自定义词库会触发干扰项质量降级。

[0.1.0]: https://github.com/Ziarant/wordpop/releases/tag/v0.1.0

