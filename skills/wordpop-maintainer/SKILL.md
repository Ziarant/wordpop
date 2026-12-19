---
name: wordpop-maintainer
description: Maintain and extend WordPop, a zero-dependency Python/Tkinter Windows vocabulary popup trainer with simpler-English multiple-choice glosses, spaced repetition, custom word packs, settings, and a sanitized GitHub release process. Use when editing word packs, distractor generation, SRS, popup or settings UI, tests, packaging, screenshots, privacy audits, or releases in this repository.
---

# WordPop Maintainer

## 何时使用

在 WordPop 仓库中做以下任一工作时使用本 Skill：

- 新增、改写或审核内置/示例词条；
- 调整出题池、干扰项、判分或反馈；
- 调整复习盒、组卷、统计或设置；
- 修改 Tk 弹窗、设置窗口、托盘或启动行为；
- 跑测试、重新生成截图、构建 Windows EXE、审计或发布。

## 不可破坏的不变量

1. **等级**：每个词条必须有 `A2–C2` 的 `level` 和严格更低的 `gloss_level`；A1 不能作为目标等级。
2. **选项**：每题恰好四个不同的英文释义，正确项是目标词的 `gloss` 原文。
3. **内置题质量**：完整池与任意单等级池中，干扰项必须与目标词同词性、主题不同、三个干扰项彼此主题不同，且 `gloss_level < entry.level`。
4. **数据**：同一词库内单词不重复；整个内置池的 `word` 和 `gloss` 不重复；所有内置词条含中文、例句、主题。
5. **零第三方运行依赖**：`wordpop/` 运行时代码只用 Python 标准库。Pillow、PyInstaller 只能出现在开发脚本/工作流依赖里。
6. **本地优先**：运行时不发起网络请求；用户数据只在 `%APPDATA%\WordPop` 或 `WORDPOP_HOME`，绝不提交 `settings.json`、`progress.db`、自定义词库副本或截图里的真实路径。
7. **语义一致**：界面的“约 10 分钟后复习”与内部 `BOX_INTERVALS_SECONDS[0]` 一致；`MASTERED_BOX = 3` 对应 7 天及以上间隔。
8. **公开安全**：任何提交、文档、截图、发布说明不得包含真实姓名/邮箱、本机用户目录、访问令牌、带凭据的 URL。

## 工作流 A：新增或修改词条

1. 编辑 `wordpop/builtin_packs/*.json` 或 `examples/` 下的示例；
2. 目标等级与释义等级都要是真实的编辑判断：释义优先用更短、更常见的词，不要把同等级词换成罕见面孔；
3. `topic` 要能区分容易混淆的近义概念；同一词性下至少保留 4 个可用主题；
4. 若新增内置词，同步更新这些数字与断言：
   - `tests/test_packs.py`：词库长度、总词数、等级计数、唯一性；
   - `tests/test_quiz.py`：`test_level_filter_counts` 与总数；
   - `tests/test_storage.py`：`pool_size` / `due_now` / 等级词数 / 大上限组卷数；
   - `tests/test_cli.py`：`pool_size`；
   - `README.md` 与 `docs/DESIGN.md` 中的数量、等级表、示例统计截图。
5. 运行：

```powershell
py -3 -m unittest tests.test_packs tests.test_quiz -v
py -3 scripts/audit_public.py
```

如果只是想扩充个人词表，优先教用户用自定义 JSON/CSV 导入，不要为了个人词表改内置题池与测试计数。

## 工作流 B：出题、判分或 SRS 变更

1. 先改纯逻辑模块 `quiz.py` / `storage.py`，不要在 UI 里堆算法；
2. 保持随机性可注入：`random.Random(seed)`；
3. 保持时间可注入：`now` 参数；
4. 更新/新增不变量测试：
   - 题库质量断言不能删弱；小池降级要单独测试；
   - 盒升级、封顶、答错重置、组卷排序与 `force` 填充；
   - 提前关闭、完成一组、最后一题后关闭的调度差异（必要时在 UI 冒烟中验证）。
5. 运行完整 `py -3 -m unittest discover -s tests -v`。

## 工作流 C：修改界面

1. 配色/字体/窗口定位先改 `wordpop/ui/theme.py`，不要在多个文件散落新颜色；
2. 弹窗布局注意：
   - 选项 `wraplength` 与窗体宽度匹配；
   - 作答后调用 `_relayout()` 让反馈面板和按钮不被裁切；
   - 关闭/销毁路径区分用户关闭（触发 `on_close`）与程序销毁（不触发）；
3. 设置窗口纵向空间有限：用 `winfo_reqheight()` 与实际高度核验；底部保存/取消按钮必须可见；不要只看 `winfo_height()`；
4. 运行 `py -3 -m unittest tests.test_ui_smoke -v`（需 Windows），并重新生成截图：

```powershell
py -3 scripts/capture_screenshots.py
```

截图脚本会使用临时 APPDATA 隔离数据，不要把它改成读取真实用户数据目录。

## 工作流 D：构建与发布

1. 版本号在 `wordpop/__init__.py`、`CHANGELOG.md`、README 徽章/说明与标签间保持一致；
2. 完整检查：

```powershell
py -3 -m compileall -q wordpop run_wordpop.py scripts
py -3 -m unittest discover -s tests -v
py -3 scripts/audit_public.py --history
git status --short
git log --format="%h %an <%ae> %s"
```

3. 仓库级身份必须是中性的，例如：

```powershell
git config user.name "WordPop Maintainer"
git config user.email "wordpop-maintainer@users.noreply.github.com"
```

不要写回全局 Git 配置。

4. 构建 EXE：

```powershell
py -3 -m pip install pyinstaller==6.22.3
py -3 scripts/build_exe.py
```

产物在 `dist/`，被 `.gitignore` 忽略；作为 GitHub Release 资产上传，**不要提交到 Git 历史**。用 `dist/WordPop.exe.sha256` 提供校验值，并在发布说明里注明未签名可能触发 SmartScreen。

5. 推送前确认远程与分支：`main` 是默认分支，标签 `vX.Y.Z` 触发 `.github/workflows/release.yml`；
6. 凭据只能从本机凭据库临时读入进程内存或使用 `gh auth`，不要写入远程 URL、文件或日志；如果凭据缺失，停止发布并向用户要登录授权；
7. 发布后从外部核对：仓库为 public、默认分支内容与本地 HEAD 一致、CI 通过、Release 有 EXE 与校验文件、README 链接可用。

## 常用命令

```powershell
py -3 run_wordpop.py                 # 启动应用
py -3 run_wordpop.py --settings      # 打开设置
py -3 run_wordpop.py --quiz          # 立即来一组
py -3 -m wordpop --stats             # 终端统计 JSON
py -3 -m unittest discover -s tests -v
py -3 scripts/audit_public.py --history
py -3 scripts/capture_screenshots.py
py -3 scripts/build_exe.py
```

## 完成定义

- [ ] 所有测试通过（Windows 上包含 UI 冒烟）；
- [ ] `audit_public.py --history` 零发现；
- [ ] 没有未预期的未跟踪文件/构建产物进入暂存区；
- [ ] 若改了界面，已查看新截图且无裁切、重叠、占位路径泄露；
- [ ] 若改了词库，README、DESIGN 与测试计数一致；
- [ ] 若做发布，公共仓库、CI、Release 资产均已从外部验证，并且没有把令牌或个人身份带入公开内容。

