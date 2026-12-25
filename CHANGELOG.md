# Changelog

## [0.0.1] — Foundation — 2026-12-23

- 建立 Vue 3 / TypeScript 前端、FastAPI 后端、SQLite WAL 和版本化数据库迁移。
- 实现首页工作台、四色秒级考研倒计时、真实今日任务统计和三科独立页面。
- 实现任务创建、编辑、完成/撤销完成、延期、软删除及审计事件和版本冲突检测。
- 新增统一任务看板、列表、Markdown 视图及授权下载。
- 支持单用户会话鉴权、来源校验、明暗主题、响应式导航。
- 新增后端测试、systemd / Caddy 部署配置、中英双语 README。

### Verification and deployment

- 生产部署至 gopost.avecove.com（HTTPS），独立 systemd 服务与 SQLite 数据目录。
- Caddy 新增独立站点文件，原配置和既有站点响应保持一致。
- 增加 Markdown 加载/筛选请求顺序处理与 SQLite 在线快照及校验工具。
- 后端 2 项测试、前端生产构建、浏览器端到端 1 项及线上烟雾测试通过；
  重启服务与隔离恢复备份验证通过。

## 0.0.2 Connect · candidate
- Scoped credentials, task API, optimistic versions, idempotency, audit and stdio MCP.
- Fixed tasks, independent recurring instances, carry-over and measured progress.

## 0.0.3 Memory · preview
- Added inbox conversion, Markdown preview, private notes adapter, links, reports and six MCP tools.
- Live Memos verification pending endpoint and authorization.

## 0.0.3 · Memory
- Verified live Memos v0.30.0 private note creation, search, append, linking and reports.
- Restrict results to the authorized account. Check content revision even when
  the remote timestamp stays unchanged. Clients must re-read before editing.
