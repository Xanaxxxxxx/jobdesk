# JobDesk

JobDesk 将 BOSS 招聘对话和飞书招聘表格、投递记录整合到同一个 Codex 插件。按下文安装后运行 `jobdesk connect codex`。批次工具可筛选职位、按小时和每日上限预留名额，并按来源统计已确认与待核实的操作。BOSS 使用 Electron，飞书技能使用已登录的 Chrome。飞书记录保存在 `~/Library/Application Support/Feishu Applications/`，可在其中的 `profile.json` 设置 `{"resume":"/绝对路径/简历.pdf"}`；可选的 `form_replacements` 字典用于替换表格措辞。

在 macOS 上让 Codex 搜深圳实习、读取招聘者对话。首次在独立的 Electron 窗口扫码，之后搜索、职位详情、聊天、草稿、发送与打招呼均在隐藏 Electron 窗口中执行，用完退出。

## 安装

准备 Python 3.12、Node.js 22.12+（含 npm）、Git 和 Codex CLI，然后执行：

```sh
git clone https://github.com/Xanaxxxxxx/boss-zhipin-mcp.git
cd boss-zhipin-mcp
./install.sh
./bin/boss-mcp login
```

完成 BOSS 的扫码或拼图验证，等职位或消息页出现后关闭登录窗口。接着安装仓库自带的 Codex 插件：

```sh
./bin/boss-mcp connect codex
```

安装脚本会在 `~/.local/bin` 建立 `boss-mcp` 入口。该目录在 PATH 中时，可在任意目录运行 `boss-mcp connect codex`。请保留安装目录；更新后重新运行安装和连接命令。连接命令确认插件启用后，会迁移这个目录按 v0.1.x 文档创建的手动注册，保留有自定义配置的条目。可用 `BOSS_CODEX_BIN` 指定支持本地 marketplace 的 Codex 可执行文件。

## 使用示例

在新的 Codex 对话里可以直接说：

- 「用 electron_read 搜深圳的 Python 实习，列出公司、岗位和链接。」
- 「用 electron_read 看会话列表，再读指定招聘者的聊天正文。」指定联系人时请使用页面上的完整显示名。同名匹配多个会话时会返回提示。打开会话可能触发已读。
- 「打开这个岗位，先给我看职责和要求。」

## 监测与数据

对话监测需要单独启动事件服务并由客户端建立订阅。有效订阅存在时，服务每轮扫描结束后等待 45 秒，再用隐藏 Electron 窗口检查最新会话摘要。短时间内的多条消息可能合并。首次扫描只建立基线。Dot 的托管连接需要使用者自行配置。

[工具与订阅说明](docs/tools.md) · [本机数据和回调内容](PRIVACY.md)
