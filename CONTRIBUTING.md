# 贡献指南

感谢你愿意改进 WordPop。这个项目很小，目标是把“用更简单的英文解释单词”这件事做得可靠、离线、好维护。

## 开发环境

- Windows 10/11（UI 冒烟测试与 EXE 构建）
- Python 3.9+，无需安装运行时第三方依赖
- 可选：`pillow`（仅重新生成截图）、`pyinstaller==6.22.3`（仅构建 EXE）

```powershell
py -3 -m unittest discover -s tests -v
py -3 scripts/audit_public.py
```

## 贡献词条

1. 改动内置词库前请先开 Issue 或说明目标等级与释义等级；
2. 保持 `gloss_level < level`，释义用词尽量更短、更常见，不使用同等级生僻词替换；
3. 一个词只表达一个清晰义项，中文对照与例句要贴近这个义项；
4. 为 `topic` 选择能区分近义概念的标签，避免让近义词互相成为干扰项；
5. 如果增加内置词数，请同步更新测试计数与 README / 设计文档；
6. 只想扩充个人词表时，使用 [JSON](examples/custom-pack.json) / [CSV](examples/custom-pack.csv) 自定义词库，不必改动内置题库。

## 贡献代码

- 纯逻辑改动放在 `quiz.py` / `packs.py` / `storage.py` / `config.py`，不要把算法写进 UI；
- 新行为要有测试；界面改动要在 Windows 上跑 `tests.test_ui_smoke` 并人工查看弹窗/设置截图；
- 运行时模块 `wordpop/` 不新增第三方依赖；新依赖若只用于开发，请写进本文档与 README；
- 保持 `main` 可运行、测试可复现；提交信息推荐 Conventional Commits（如 `feat(quiz): ...`、`docs: ...`）。

## 隐私红线

提交前必须确保：

- 不包含 `%APPDATA%\WordPop` 下的真实数据、数据库、自定义词库或 `settings.json`；
- 不包含个人邮箱、真实姓名、本机用户目录、私有 URL、令牌或私钥；
- 截图不显示真实用户名/个人学习数据（重新生成截图的脚本已隔离数据目录）；
- 不修改全局 Git 身份，不把令牌写入远程 URL；
- `py -3 scripts/audit_public.py --history` 通过。

## Pull Request

PR 描述请写清：

1. 改了什么、为什么；
2. 影响的词条/等级/题池规模；
3. 跑了哪些测试；
4. 是否更新了截图或文档。

