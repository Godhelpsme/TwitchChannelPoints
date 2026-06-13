# 贡献指南

> English: [CONTRIBUTING.md](./CONTRIBUTING.md)

## 开始之前

提交 issue 或 pull request 前，请先确认：

- 已阅读 [行为准则](./CODE_OF_CONDUCT.zh-CN.md)。
- 已查看现有 issues，确认没有重复问题或重复需求。

## Fork 仓库

你可以通过以下方式 fork 仓库：

- 使用 GitHub Desktop：参考 GitHub Desktop 的安装、配置和 fork 文档。
- 使用命令行：先 fork 仓库，再 clone 到本地开发。
- 使用 GitHub Codespaces：在浏览器中 fork、编辑和预览，不需要本地安装环境。

## 提交 Pull Request

完成修改后，打开 pull request 并说明修改目的、影响范围和验证方式。提交前建议先做自查。

### 自查清单

- [ ] 修改覆盖了 issue 或需求中的所有关键点。
- [ ] 内容和代码在技术上是准确的。
- [ ] 已阅读并填写 PR 模板中的必要信息。
- [ ] 文档修改已检查语法、拼写和格式。
- [ ] 新增或修改的列表、表格、代码块能正确渲染。
- [ ] 如果有 CI 或检查失败，已经修复或说明原因。

## 可贡献内容

你可以通过以下方式参与：

- 报告 bug。
- 提出新功能或改进建议。
- 修复问题并提交 pull request。
- 改进文档。
- 帮助其他用户定位问题。

## Issues

issue 可用于报告 bug、提出功能请求或寻求帮助。创建 issue 时，请尽量提供：

- 运行环境。
- 复现步骤。
- 实际行为和期望行为。
- 相关日志或截图。
- 你已经尝试过的排查方式。

## Labels

常见 label 含义：

- `bug`：功能异常。
- `documentation`：文档新增或改进。
- `duplicate`：重复 issue 或 PR。
- `enhancement`：新功能或增强。
- `help wanted`：需要协助。
- `improvements`：对已有功能的改进建议。
- `invalid`：无效问题。
- `question`：需要更多信息。
- `wontfix`：暂不处理。

## Python 代码风格

Python 代码使用 Black 格式化。建议使用 pre-commit：

```bash
pip install pre-commit
pre-commit install
```

提交前请确认格式化和静态检查通过。

## 修改反馈

维护者可能会通过 review comment 或 suggested changes 要求调整。请在更新后回复相关讨论，并在问题解决后标记为 resolved。
