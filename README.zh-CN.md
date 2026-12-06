# BOSS 直聘 MCP

在 macOS 上让 Codex 搜深圳实习、读取招聘者对话。首次在独立的 Electron 窗口扫码，此后读取工具在隐藏窗口里加载网页，用完自动退出。Chrome 工具另外支持查看职位详情、编辑草稿和打招呼。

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
- 「用 Chrome 打开这个岗位，先给我看职责和要求。」Chrome 需要单独登录 BOSS，并允许启动工具的应用通过 macOS 辅助功能操作 Chrome。

## 监测与数据

对话监测需要单独启动事件服务并由客户端建立订阅。有效订阅存在时，服务每轮扫描结束后等待 45 秒，再用隐藏 Electron 窗口检查最新会话摘要。短时间内的多条消息可能合并。首次扫描只建立基线。Dot 的托管连接需要使用者自行配置。

[工具与订阅说明](docs/tools.md) · [本机数据和回调内容](PRIVACY.md)
