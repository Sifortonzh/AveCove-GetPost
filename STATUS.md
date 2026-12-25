# GoPost · 开发状态

更新时间：2026-12-23  
当前版本：**v0.0.1 Foundation，已上线**。

## 实际完成

- Vue 3 / TypeScript / Vite 前端，FastAPI 后端，SQLite WAL 与版本化 SQL 迁移。
- 战略首页：北京时间 2027-12-18 08:30:00 的四色秒级倒计时；今日任务、完成数量、预计/剩余耗时、遗留提示和三学科入口。
- 任务：创建、编辑、完成及撤销完成、延期、软删除；学科、优先级、预计时长、计划日期、来源、创建时间；操作记录、版本冲突校验。
- 看板、列表、Markdown 共用数据库，授权 Markdown 下载；政治、英语一、西综独立页面及学科模块。
- 单用户密码登录，HttpOnly/Secure 会话 Cookie、来源和写请求校验、登录限速；明暗主题，桌面顶部和移动端底部导航。
- 真实空状态：生产库无任务；未填入虚构成绩或学习记录。
- 中英 README、基础测试、systemd/Caddy 部署配置、在线备份脚本与回滚说明。

## 部署

- URL：[https://gopost.avecove.com](https://gopost.avecove.com)
- GitHub：[Sifortonzh/AveCove-GetPost](https://github.com/Sifortonzh/AveCove-GetPost)
- SSH：`ten_m1`，DNS A：43.133.66.178。
- 部署源码 commit：`245cbda810e0b0edecfef96af6b6a486abd93f02`，tag `v0.0.1`；后续仅更新交付状态文档。
- 独立目录：`/opt/avecove-gopost/current` 指向对应 release；`gopost.service` active、enabled，服务账户 gopost，监听 127.0.0.1:8765。
- 生产库：`/var/lib/gopost/gopost.sqlite3`（0600），状态目录 0700；登录哈希配置位于 /etc/gopost/gopost.env（root 0600）。
- Caddy 单独配置 /etc/caddy/sites/gopost.caddy；原配置已备份、validate 和 reload 成功。原 Caddyfile 与全部已有站点文件校验和一致。
- 备份：/var/backups/gopost/ 下已有 Caddy 备份及 SQLite 在线快照，隔离复制恢复并通过 integrity_check、迁移表和任务查询。生产数据库与发布目录隔离。
- 重启 GoPost 后 health 正常；未重启整台共享服务器。

## 验收与测试记录

| 验收 | 结果 |
| --- | --- |
| 公网 HTTPS、首页及任务/三科内页直接访问 | 通过，HTTP 200；有效 TLS 校验 |
| 固定目标时间、四色及实时秒数 | 通过，接口与浏览器验证，桌面/移动端截图检查 |
| 持久化 CRUD、延期、软删除、审计与版本冲突 | 通过，API 临时库测试，重新启动应用后仍可读 |
| 看板、列表、Markdown 视图一致、Markdown 下载 | 通过，真实浏览器端到端验证 |
| 私有读/写/删除/下载的认证 | 未登录线上 GET/POST/DELETE 均 401，登录及退出通过 |
| 手机响应式、明暗模式 | Chromium 375px 及桌面 1280px 验证；页面无横向溢出 |
| Caddy validate、其他站点、恢复与回滚 | 通过；8 个原站点部署前后响应码一致（7 个 200、1 个 303），GoPost service active/enabled，隔离备份恢复通过 |

测试命令：

- `.venv/bin/python -m pytest -q`（2 passed，测试客户端依赖有弃用提示）
- `cd frontend && npm run build`（Vue TypeScript 检查/Vite build 成功）
- `cd frontend && npx playwright test --reporter=line`（1 passed，多步骤浏览器流程）
- `cd frontend && npm audit --omit=dev`（生产依赖 0 已报告漏洞）
- 线上浏览器复核登录、真实空状态、Markdown、下载、移动端、主题、退出；API/HTTPS 验证及 Caddy 原配置校验和比对通过。

## 遗留与下一步

- 单用户鉴权；独立 Agent scoped tokens、MCP、幂等接口和 Hermes/Codex 集成属于 v0.0.2。
- Memos、智能调度、多级计划、日历、知识掌握度及成绩分析依路线图后续推进。
- 备份为手动脚本，自动备份与异地恢复策略仍待后续版本。
- 未执行共享生产机整机重启；GoPost 服务启动、启用及重启恢复已实测。
- 原始倒计时参考截图未包含在本次压缩包中，依据 PRD 与 DESIGN 文字要求实现。

## Connect 开发检查点
v0.0.2 候选：API 测试 3 项、浏览器回归 1 项及 MCP stdio 发现 13 个工具和 today 调用通过。待部署，Hermes 网关在线，Telegram 已连接，Memos 在独立服务器，待确认地址及授权。

## v0.0.3 Memory · 联调
独立测试库连接真实 Memos 0.30.0，已验证私有创建、重复请求、搜索、编辑、旧版本冲突、任务关联及解除、报告归档。测试笔记已清理。部署前回归 4 项通过，生产构建成功。
