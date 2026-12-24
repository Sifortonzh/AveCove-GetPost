# AveCove GoPost

[English](README.md)

面向中国研究生入学考试的 AI 原生个人备考工作台。

v0.0.1 Foundation 提供秒级考研倒计时、今日工作台、政治（101）、英语一（201）、
西综（306）学科入口、持久化任务管理、统一数据的看板/列表/Markdown 视图和单用户会话鉴权。
技术栈为 Vue 3、TypeScript、FastAPI 和 SQLite。

- [GoPost 网站](https://gopost.avecove.com)
- [产品需求](PRD.md) · [设计规范](DESIGN.md) · [技术架构](ARCHITECTURE.md)
- [路线图](ROADMAP.md) · [开发状态](STATUS.md) · [变更记录](CHANGELOG.md)
- [部署说明](deploy/README.md)

## 本地开发

推荐 Python 3.12+、Node.js 22。依赖安装、前端构建、环境变量及本地启动步骤见
[English README](README.md)。后端测试：`.venv/bin/python -m pytest -q`。

请勿提交生产凭据、私人任务或数据库备份。

[连接指南](integrations/README.md) · [Connect 与 Memory 验收记录](STATUS.md)
