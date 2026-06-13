# Twitch Channel Points Miner v2 中文说明

> 本文是中文快速说明，不是英文 README 的完整逐字翻译。完整参数仍以 [README.md](./README.md) 和代码为准。

## 相关中文文档

- [贡献指南](./CONTRIBUTING.zh-CN.md)
- [行为准则](./CODE_OF_CONDUCT.zh-CN.md)
- [Clone 徽章](./CLONE.zh-CN.md)
- [Traffic 徽章](./TRAFFIC.zh-CN.md)

## 项目用途

Twitch Channel Points Miner v2 是一个用于自动获取 Twitch 频道点数的 Python 工具。它可以监听主播开播、上报观看、领取奖励、跟随 raid、领取 Drops/Moments，并可按配置参与预测投注。

这个项目依赖 Twitch 的接口行为，接口变动可能导致功能失效。自动化使用也可能违反 Twitch 的服务条款，账号风险需要自行评估。

## 安装依赖

推荐先创建虚拟环境：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

如果系统 Python 禁止全局 pip 安装，请使用虚拟环境，不要强行改系统包管理。

## 基础运行方式

复制 `example.py` 为自己的 runner，例如：

```bash
cp example.py run.py
```

然后编辑 `run.py` 里的 Twitch 用户名、streamers、日志、预测、Drops 等配置：

```bash
python3 run.py
```

首次登录会使用 Twitch 设备码 OAuth 流程，按终端提示打开激活页面并输入验证码。登录 token 会保存到 `cookies/<username>.pkl`。

## WebUI 配置

仓库提供了本地 WebUI，用于配置多账号并生成 runner 文件：

```bash
python3 webui.py --host 127.0.0.1 --port 5050
```

打开：

```text
http://127.0.0.1:5050/
```

WebUI 会保存配置到：

```text
webui_config/accounts.json
```

生成的 runner 位于：

```text
generated_run/run_<username>.py
generated_run/run_all.py
```

`run_<username>.py` 用于单账号运行，`run_all.py` 会为所有启用账号分别启动独立 Python 子进程。

## 多账号隔离说明

`run_all.py` 是进程级隔离：

- 每个账号一个独立 Python 进程。
- 每个账号有独立的 miner 实例、WebSocket、线程和日志队列。
- cookie 默认按用户名保存到 `cookies/<username>.pkl`。
- 日志默认按用户名保存到 `logs/<username>.log`。
- analytics 默认按用户名保存到 `analytics/<username>/`。

但它不是容器级隔离：

- 多账号仍共享同一台机器、同一个公网 IP 和同一个项目目录。
- analytics 端口需要为每个账号配置不同端口。
- 相同用户名会复用同一套 cookie、日志和 runner 文件。
- `run_all.py` 只负责启动和 Ctrl+C 终止，不负责崩溃自动重启。

需要更强隔离时，建议每个账号单独运行 runner，或使用 Docker/容器并挂载独立目录。

## 代理说明

当前没有内置的 per-account 代理配置。简单场景可以在启动 runner 前使用环境变量：

```bash
HTTP_PROXY=http://127.0.0.1:7890 HTTPS_PROXY=http://127.0.0.1:7890 python3 generated_run/run_<username>.py
```

这种方式通常只覆盖 `requests` 发起的 HTTP 请求，不保证覆盖所有连接：

- PubSub WebSocket 需要显式代理参数才可靠。
- IRC chat 是 TCP 连接，普通 HTTP 代理通常不生效。
- 多账号在同一环境变量下会共用代理。

如果要把代理用于多账号隔离，需要后续在代码里实现每账号代理配置。

## 常用配置入口

常见配置分布在：

- `LoggerSettings`：日志输出、文件保存、颜色、时区、通知。
- `StreamerSettings`：预测、raid、Drops、Moments、watch streak、chat。
- `BetSettings`：预测投注策略、投注比例、上限、延迟、过滤条件。
- `priority`：多主播同时在线时的观看优先级。

默认情况下，项目最多同时选择两个在线频道上报观看。

## 目录说明

运行后常见目录：

```text
cookies/              登录 token
logs/                 运行日志
analytics/<username>/ analytics 数据
webui_config/         WebUI 账号配置
generated_run/        WebUI 生成的 runner
```

## 常见问题

### WebUI 打不开

确认命令是否仍在运行，端口是否被占用：

```bash
python3 webui.py --host 127.0.0.1 --port 5050
```

如果安装了 Flask，会使用 Flask server；没有 Flask 时会使用标准库 HTTP server fallback。

### ERR_BADAUTH

通常是 cookie 过期。删除对应文件后重新登录：

```text
cookies/<username>.pkl
```

### analytics 端口冲突

多账号启用 analytics 时，每个账号需要不同端口，例如 5000、5001、5002。

## 免责声明

本项目用于学习和自动化实验。Twitch 接口和规则可能变化，自动化行为可能带来账号限制、封禁或其他风险。使用前请自行评估风险。
