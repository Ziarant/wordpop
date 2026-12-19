<div align="center">
  <img src="assets/wordpop-256.png" width="112" alt="WordPop 应用图标">
  <h1>WordPop · 弹窗背单词</h1>
  <p><strong>用更简单的英文，解释更值得记的英文。</strong></p>
  <p>
    <a href="https://github.com/Ziarant/wordpop/actions/workflows/ci.yml"><img src="https://github.com/Ziarant/wordpop/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="https://github.com/Ziarant/wordpop/releases/latest"><img src="https://img.shields.io/github/v/release/Ziarant/wordpop?display_name=tag&sort=semver" alt="最新 Release"></a>
    <img src="https://img.shields.io/badge/python-3.9%2B-0E6B5C" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/license-MIT-D5963D" alt="MIT License">
  </p>
  <p>Windows 原生弹窗 · 四选一英文释义 · 间隔复习 · 本地离线 · 零第三方运行依赖</p>
</div>

---

**WordPop 是一个 Windows 桌面背单词工具。** 它会在你工作或学习的间隙弹出一张小卡片：上面是一个目标单词，下面是四个英文释义，你要选出**意思最接近**的那一个。

它和常见的“单词 → 中文”选择题不同：四个选项全部是英文，而且释义用词刻意比目标词**至少低一个 CEFR 级别**。例如给 `exhausted` 的选项里会出现 `very tired`，而不是同等级的 `fatigued`。答完后才显示中文对照、例句和下次复习时间，帮助你把“英文词形 → 简单英文解释”直接连起来。

| 答题：四个低阶英文释义 | 答后反馈：对错、中文、例句与复习时间 |
| --- | --- |
| ![答题界面](docs/screenshots/quiz-question.png) | ![反馈界面](docs/screenshots/quiz-feedback.png) |

<details>
<summary>查看设置后台与学习数据截图</summary>

| 词库与难度 | 弹窗节奏 |
| --- | --- |
| ![词库与难度设置](docs/screenshots/settings-packs.png) | ![弹窗节奏设置](docs/screenshots/settings-schedule.png) |

![学习数据与难度正确率](docs/screenshots/settings-stats.png)

</details>

## 核心设计

1. **先保证“释义真的更简单”**：每个词条同时声明目标等级 `level` 和释义等级 `gloss_level`，导入与启动时都会校验 `gloss_level < level`，不满足就不能进入词库。
2. **四个选项都必须是英文释义**：正确项是目标词的低阶英文解释；三个干扰项来自其他词条的释义。
3. **让干扰项“像但不错”**：优先选**同词性、不同主题**且释义等级低于目标词的词条，并尽量避免三个干扰项来自同一主题；在满足这些条件的候选里，再优先选释义等级、目标等级和长度更接近的。内置词库中，每道题的三个干扰项都满足同词性、不同主题、彼此不同主题，且释义等级同样低于目标词。
4. **答完再揭晓**：中文对照和例句只在作答后出现，避免中文或例句提前泄露答案。
5. **少量多次 + 间隔重复**：答对进入下一复习间隔，答错回到最短间隔并在约 10 分钟后优先重练。
6. **词源、难度和节奏都可配置**：全部在设置窗口里完成，不需要改配置文件；学习数据只保存在本机。

更完整的架构、算法与取舍见 [设计文档](docs/DESIGN.md)。

## 下载与运行

### 方式 A：下载 Windows 可执行文件

前往 [Releases](https://github.com/Ziarant/wordpop/releases/latest) 下载 `WordPop.exe`（约 10 MB，64 位 Windows 10/11，单文件、免安装、无需 Python）。

> 可执行文件没有购买代码签名证书，首次运行时 Windows SmartScreen 可能提示“未知发布者”。请只从本仓库的 Releases 页面下载，并用同页提供的 `.sha256` 文件核对校验值。

### 方式 B：从源码运行

要求 **Python 3.9+**（Windows 官方安装包默认包含 Tkinter），运行时不需要安装任何第三方 Python 包。

```powershell
# 启动应用：常驻系统托盘，约 2 秒后弹出第一组
py -3 run_wordpop.py

# 也可以直接打开设置，或立刻来一组
py -3 run_wordpop.py --settings
py -3 run_wordpop.py --quiz
```

也可以双击 [run-wordpop.cmd](run-wordpop.cmd)。它会优先使用 `pyw` / `pythonw` 启动，不保留控制台窗口。

其他命令：

```powershell
py -3 -m wordpop --stats    # 输出学习统计 JSON 后退出
py -3 -m wordpop --version
```

首次运行没有配置时，默认启用全部三套内置词库和 A2–C2 五个难度。若系统托盘不可用（例如非 Windows 或受限桌面），程序会自动打开设置窗口作为可见的控制入口；设置窗口关闭后程序退出。

## 怎么用

- **选择答案**：点击选项，或按 `1–4` / `A–D`。
- **查看反馈**：答对会显示绿色，答错时正确项标绿、你的选择标红；下方显示中文、例句和下次复习时间。
- **继续**：答完后按 `Enter`、空格或点击“下一题”；整组结束后弹出小结，可按 `R` 再来一组。
- **稍后再说**：按 `Esc` 或点右上角 `×` 关闭未完成的弹窗，程序默认在 10 分钟后（可调）再提醒。
- **后台常驻**：Windows 托盘图标右键菜单提供“立即背一组 / 设置… / 暂停或继续提醒 / 退出 WordPop”。左键单击托盘图标也会立即来一组。
- **提醒间隔**：完成一组后，下一组默认在 30 分钟后（可调）出现；关闭“启用定时提醒”后只保留手动开始。

### 间隔复习规则

进度保存在本地 SQLite 中，采用五个盒子的 Leitner 式调度：

| 状态 | 下次复习 |
| --- | --- |
| 新词 · 答错 | 约 10 分钟后 |
| 首次答对 / 连续答对 1 次 | 1 天后 |
| 连续答对 2 次 | 3 天后 |
| 连续答对 3 次（达到“已掌握”） | 7 天后 |
| 连续答对 4 次及以上 | 14 天后 |

答错会把该词重置到最短间隔；下次到期的旧词优先于新词，同组内不重复。选择“立即背一组”时，若到期词不足，会用后续到期词按时间从早到晚补齐。

## 设置后台

右键托盘图标 → **设置…**，或启动时加 `--settings`。设置窗口有三个标签页：

- **词库与难度**
  - 选择目标难度 `A2 入门 / B1 进阶 / B2 中高 / C1 高阶 / C2 精通`，或使用“基础 / 均衡 / 挑战 / 全部”预设；
  - 勾选启用的内置词库；
  - 导入自定义 `.json` / `.csv` 词库，或移除之前导入的自定义词库；
  - 实时显示当前出题池的词数。
- **弹窗节奏**
  - 每轮题数 `3–12`、提醒间隔 `1–240 分钟`、提前关闭后的稍后提醒 `1–120 分钟`；
  - 弹窗位置（右下角 / 屏幕中央）、始终置顶、提示音、启用定时提醒；
  - “登录 Windows 后自动启动”：只写入当前用户的 `Run` 启动项，不需要管理员权限。如果之后移动了程序目录，需要重新勾选一次保存。
- **学习数据**
  - 累计作答、总正确率、已掌握词数、当前待复习词数；
  - 各目标难度的正确率柱状图；
  - 打开本地数据目录；
  - 重置学习进度（会二次确认，不影响词库与设置）。

所有更改在点击“保存设置”后生效，配置采用“写临时文件再原子替换”的方式保存。

## 内置词库

三套内置词库共 **112** 个词条，全部为本项目自编的常见英语词汇、英文释义、中文对照和例句，不来自版权词典抓取。

| 词库 | ID | 适用等级与数量 | 定位 |
| --- | --- | --- | --- |
| 核心高频 | `core` | A2 × 19 · B1 × 21（40 词） | 生活、校园与日常交流 |
| 校园进阶 | `campus` | B1 × 14 · B2 × 22（36 词） | 学术阅读与书面表达 |
| 高阶表达 | `advanced` | B2 × 9 · C1 × 21 · C2 × 6（36 词） | 深度阅读、写作与学术表达 |

合计：A2 × 19、B1 × 35、B2 × 31、C1 × 21、C2 × 6。CEFR 等级是项目内的编辑估计，不是官方认证数据。

## 自定义词库格式

可直接导入 [JSON 示例](examples/custom-pack.json) 或 [CSV 示例](examples/custom-pack.csv) 查看效果。导入后会复制到 `%APPDATA%\WordPop\packs\`，并在保存设置后生效。

### JSON

```json
{
  "schema_version": 1,
  "name": "旅行补充词",
  "description": "一句话说明",
  "words": [
    {
      "word": "commute",
      "pos": "verb",
      "level": "B1",
      "gloss": "travel to and from work or school every day",
      "gloss_level": "A2",
      "meaning_zh": "通勤；上下班往返",
      "example": "She commutes to the office by train.",
      "topic": "travel"
    }
  ]
}
```

### CSV

首行表头固定为：

```text
word,pos,level,gloss,gloss_level,topic,meaning_zh,example
```

前六列必填，`meaning_zh`、`example` 可留空。文件需为 UTF-8（可带 BOM）。

### 校验规则

| 字段 | 规则 |
| --- | --- |
| `word` | 以英文字母开头的英文单词或短语，2–40 个字符；同一词库内不重复 |
| `pos` | `noun` / `verb` / `adjective` / `adverb`，也接受 `n` / `v` / `adj` / `adv` |
| `level` | `A2`–`C2`；不能是 A1，因为 A1 没有更简单的释义等级 |
| `gloss` | 8–180 个字符的英文释义，不能包含中文 |
| `gloss_level` | `A1`–`C2`，且必须严格低于目标词的 `level` |
| `topic` | 2–30 个字符的主题标签，如 `travel`、`feelings`；用于让干扰项避开同一主题 |
| `meaning_zh` / `example` | 可选；中文不超过 80 字符，例句不超过 300 字符 |

提示：要让四选一始终有合适的干扰项，启用后的词池至少需要 **4 个不同的词**。词池很小或某词性词条不足时，生成器会逐级放宽“同词性、不同主题”的限制；仍然能出题，但选项质量会下降。跨词库重复的单词在构建出题池时会自动去重。

## 项目结构

```text
wordpop/
  app.py                 # 托盘、调度、答题会话与设置保存的编排
  quiz.py                # 出题池、干扰项选择、四选一题目与判分
  packs.py               # 内置/自定义词库读取、校验、导入与安全删除
  storage.py             # SQLite 进度、Leitner 调度与学习统计
  config.py              # 设置模型、校验与原子保存
  models.py              # 词条/词库模型与 CEFR/POS 规则
  autostart.py           # Windows 当前用户启动项
  paths.py               # 数据目录与资源定位
  builtin_packs/         # 三套内置 JSON 词库（112 词）
  ui/
    popup.py             # 答题弹窗、答后反馈、本组小结
    settings_window.py   # 三标签设置后台与统计图
    tray.py              # 纯 ctypes 的 Windows 托盘图标
    theme.py             # 配色、字体、控件与窗口定位
tests/                   # 50 项 unittest：规则、存储、词库、CLI、审计、UI 冒烟
examples/                # 可直接导入的 JSON / CSV 示例词库
scripts/
  audit_public.py        # 公开前的脱敏扫描
  build_exe.py           # PyInstaller 单文件 Windows 构建
  capture_screenshots.py # 从真实 Tk 窗口重新生成文档截图
docs/
  DESIGN.md              # 产品与技术设计
  SKILLS.md              # 这次交付沉淀的 skills 总结
skills/wordpop-maintainer/SKILL.md  # 给代码 Agent 的仓库维护 Skill
assets/                  # 图标
```

## 开发与测试

```powershell
# 50 项测试；Windows 上包含真实 Tk 窗口的端到端冒烟测试
py -3 -m unittest discover -s tests -v

# 语法编译检查
py -3 -m compileall -q wordpop run_wordpop.py scripts

# 公开前脱敏审计（可加 --history 检查 Git 提交身份与历史文件名）
py -3 scripts/audit_public.py --history
```

GitHub Actions 的 [CI 工作流](.github/workflows/ci.yml) 会在 Ubuntu（3.9 使用 22.04）/ Windows 与 Python 3.9 / 3.12 上运行测试；[发布工作流](.github/workflows/release.yml) 在推送 `v*` 标签时运行测试并构建 Windows 发布资产。

### 构建 Windows 可执行文件

```powershell
py -3 -m pip install pyinstaller==6.22.3
py -3 scripts/build_exe.py
# 产物：dist\WordPop.exe 和 dist\WordPop.exe.sha256
```

### 重新生成 README 截图

截图由真实 Tk 窗口生成，数据目录隔离在临时目录中，学习数据页显示的是脱敏后的 `%APPDATA%\WordPop`。

```powershell
py -3 -m pip install pillow
py -3 scripts/capture_screenshots.py
```

## Skills 总结

这次交付沉淀的不只是代码，还包括一套可复用的工作方法：

- [docs/SKILLS.md](docs/SKILLS.md)：**6 项能力总结**——低阶释义四选一出题、间隔复习调度、Windows 桌面集成、词库治理与后台、隐私优先发布、可复现验证，以及每项能力的边界。
- [skills/wordpop-maintainer/SKILL.md](skills/wordpop-maintainer/SKILL.md)：可直接交给代码 Agent 的 **WordPop Maintainer Skill**，说明新增词条、调整出题、扩展界面、跑测试、脱敏与发布时的固定流程和红线。

简要来说，最关键的三个经验是：

1. 把“释义必须更简单”写成**可执行的数据约束**，而不是靠文案自觉；
2. 干扰项质量要同时约束**词性、主题隔离和释义难度**，并为小词库保留可解释的降级顺序；
3. 发布前把**配置、数据库、截图、提交身份、脚本扫描**都当作脱敏范围，而不是只删除一个 `.env`。

## 隐私与脱敏

- 运行时完全离线：不登录、不联网、无遥测、无第三方依赖。
- 学习进度、设置和自定义词库只保存在本机 `%APPDATA%\WordPop\`；设置 `WORDPOP_HOME` 可切换到隔离目录。数据文件已写入 [.gitignore](.gitignore)。
- 文档与截图使用合成词条和 `%APPDATA%\WordPop` 占位路径，不包含本机用户名、个人邮箱或访问令牌。
- Git 提交使用仓库级中性身份，不继承本机全局 Git 姓名、邮箱。
- [scripts/audit_public.py](scripts/audit_public.py) 扫描所有拟公开文件中的令牌形态、私钥块、个人邮箱、用户目录路径、私有 IP 和禁止公开的文件名；只报告位置与规则，不打印匹配内容。`--history` 额外检查提交身份与历史文件名。

详细说明见 [设计文档的隐私章节](docs/DESIGN.md#隐私与脱敏)。

## 已知限制

- 当前内置 112 词，覆盖常见中高频词，但不是完整词典；CEFR 与释义等级是编辑估计。
- 干扰项筛选是规则算法（同词性 + 主题 + 等级），不使用语义向量模型；小规模自定义词库的选项质量可能下降。
- 目前只有 Windows 桌面弹窗与系统托盘；其他平台可用源码以 Tk 窗口模式运行，但没有托盘和开机自启。
- 没有云同步、语音朗读、图片释义或移动端。
- 发布用 EXE 未做代码签名。

## 参与贡献

欢迎补充词条、修正英文释义或改进界面。提交前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)，并运行测试与脱敏审计。变更记录见 [CHANGELOG.md](CHANGELOG.md)。

## License

[MIT](LICENSE) © 2026 WordPop contributors
