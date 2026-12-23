# GoPost · 开发状态

当前目标：v0.0.1 Foundation（开发中，尚未上线）。
- 本地：`/Users/zhongyunxing/AveCove/AveCove-GetPost`，已通过 SSH 克隆空仓库，已从用户附件导入基线文档。
- 服务器：`ten_m1` SSH 已验证，Ubuntu、Python 3.12、Caddy active；sudo 可用；现有配置验证通过。服务端 DNS A 解析为 43.133.66.178，无 AAAA。
- 选择 Vue 3 + TS + Vite、FastAPI + SQLite WAL 与 SQL 迁移；单用户会话认证；独立 systemd 服务、Caddy sites 子配置、回环监听、持久数据目录。
- 待完成：代码、单元与端到端验证、部署、HTTPS、备份恢复、发布。

已实现：完整首版 UI、任务 CRUD / 完成 / 延期 / 软删除及审计、统一三视图/导出、三学科、会话登录和来源校验、数据库迁移。
本地已验证：Python API 2 项测试通过；Vue TypeScript + Vite build 通过；Playwright Chromium E2E 1 项通过（倒计时、登录、任务 CRUD/刷新、三视图、导出、内页、移动端与主题）；生产依赖 npm audit 0 漏洞。
服务器 Python 缺少 ensurepip，采用系统 pip 的 --python 参数安装至独立无 pip venv，避免升级系统 Python 与其他服务依赖。
下一步：发布提交、上传构建并独立部署、HTTPS/登录/数据库备份和恢复检查，更新最终状态。
