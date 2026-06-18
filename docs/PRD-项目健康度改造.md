# 小自习室 — 项目健康度改造 PRD

> **文档状态**：待审核
> **创建日期**：2026-06-18
> **版本**：1.0
> **来源**：2026-06-18 全项目代码审查

---

## Problem Statement

小自习室已从最初的"错题本工具"演进为一个功能丰富的学习管理平台（学生端、教师端、管理端 + AI 辅助 + 英语学习），但代码质量和架构未能跟上功能增长的速度。当前面临的核心问题：

1. **安全性风险**：JWT 密钥可能已随 `.env` 文件泄露到 Git 历史；登录锁定和 API 限流使用进程内存存储，在多 worker 部署下完全失效。
2. **架构瓶颈**：SQLite + WAL 模式在 gunicorn 多 worker 下存在并发写入冲突风险；`main.py` 2629 行包含了认证、用户管理、备份等大量本应独立的路由逻辑。
3. **可维护性恶化**：前端存在 79KB 的巨型单文件组件和 34KB 的 API 封装文件；后端 163 处裸 `except Exception` 使线上问题难以排查。
4. **工程化缺失**：仅一个 `main` 分支，无发布流程；测试未 mock AI 调用，每次 CI 运行消耗 API 费用；EnglishPlayer 模块已从代码中消失但文档未更新。

这些问题如果不解决，随着用户量和功能继续增长，系统将越来越难以维护，且存在被攻击和数据丢失的风险。

---

## Solution

执行三个 Sprint 的迭代改造计划，按"安全 → 架构 → 质量"的顺序推进：

- **Sprint 1（安全 & 稳定）**：轮换 JWT 密钥、审计 Git 历史、将登录锁定和限流迁移到 Redis、明确环境配置。
- **Sprint 2（架构升级）**：SQLite → PostgreSQL 迁移、拆分 `main.py` 为独立路由模块。
- **Sprint 3（偿还技术债）**：前端大组件拆分、前端 API 层模块化、异常处理规范化。

改造完成后，系统应具备：生产级安全防护、可水平扩展的数据库、模块化的前后端代码结构、标准化的异常处理体系。

---

## User Stories

### Sprint 1：安全 & 稳定

1. 作为系统管理员，我希望 JWT 密钥支持一键轮换，且旧密钥泄露后不会影响现有用户会话，以保证安全性。
2. 作为系统管理员，我希望确认 `.env` 等敏感文件从未出现在 Git 历史中，以免敏感信息泄露。
3. 作为后端开发者，我希望登录失败锁定机制使用 Redis 存储而不是进程内存，以确保多 worker 部署下的安全性。
4. 作为后端开发者，我希望 API 频率限制使用 Redis 存储而不是进程内存，以确保多 worker 部署下限流正确生效。
5. 作为运维人员，我希望生产环境和开发环境有明确的区分开关（PRODUCTION 环境变量），且代码行为有清晰差异。
6. 作为开发者，我希望 `print()` 调试语句和敏感日志在生产环境自动屏蔽，避免信息泄露和日志膨胀。
7. 作为系统管理员，我希望 `ecdict.db`（107MB 词典文件）不在代码仓库中，改为首次启动时自动下载。
8. 作为新加入的开发者，我看到 `.env` 文件里 `PRODUCTION=true` 时能明确知道这是一个"真"生产环境还是开发环境的模拟配置。

### Sprint 2：架构升级

9. 作为后端开发者，我希望数据库从 SQLite 迁移到 PostgreSQL，以支持真正的并发读写和高并发场景。
10. 作为后端开发者，我希望迁移过程支持零停机（或最小停机），且提供一键回滚方案。
11. 作为后端开发者，我希望 `main.py` 中残留的路由逻辑（登录、注册、用户管理、备份管理等）全部提取到独立的路由模块中。
12. 作为后端开发者，我希望每个路由模块使用 FastAPI 的 `APIRouter` 并通过 `app.include_router()` 注册，保持与其他已拆分模块一致的风格。
13. 作为前端开发者，我希望有一个清晰的 API 调用约定，知道每个后端模块对应哪个前端 API 文件。

### Sprint 3：偿还技术债

14. 作为前端开发者，我希望 `StudentPractice.vue`（79KB）拆分为多个子组件，每个子组件职责单一，便于独立开发和测试。
15. 作为前端开发者，我希望 `StudentWrongQuestionsSimple.vue`（62KB）拆分为多个子组件。
16. 作为前端开发者，我希望 `StudentProfile.vue`（48KB）拆分为多个子组件。
17. 作为前端开发者，我希望 `AdminQuestions.vue`（38KB）拆分为多个子组件。
18. 作为前端开发者，我希望 `AdminStudents.vue`（34KB）拆分为多个子组件。
19. 作为前端开发者，我希望 `AdminKnowledge.vue`（33KB）拆分为多个子组件。
20. 作为前端开发者，我希望 `api/index.js`（34KB）按业务模块拆分为 `api/users.js`、`api/questions.js`、`api/review.js` 等独立文件。
21. 作为后端开发者，我希望异常处理从裸 `except Exception` 改为具体的异常类型 + 结构化日志，以便线上排查问题。
22. 作为后端开发者，我希望 AI 调用的测试用例使用 mock，避免每次 CI 运行消耗 API 费用。
23. 作为前端开发者，我希望 `views/student/` 目录下的备份文件和备份文件夹被清理，保持目录整洁。
24. 作为新加入的开发者，我希望 `models.py`（ORM 模型）和 `models/`（AI 模型存储）的命名歧义被消除。

### 文档与工程化

25. 作为新加入的开发者，我希望 README 中的项目结构说明与实际代码一致（如 EnglishPlayer 模块的状态说明）。
26. 作为开发者，我希望有明确的 Git 分支策略（如 `main` + `develop` + `feature/*`），而不是所有人都在 `main` 上提交。
27. 作为运维人员，我希望有 Docker / Docker Compose 的一键部署文档，而不是散落在各处的配置片段。
28. 作为系统管理员，我希望备份文件支持加密存储，且提供备份恢复的操作手册。
29. 作为 QA，我希望有测试覆盖率报告，且明确哪些模块需要优先补充测试。

---

## Implementation Decisions

### Sprint 1 决策

**D1.1 — JWT 密钥轮换**
- 生成新的 JWT 密钥，通过环境变量注入
- 使用 `git filter-branch` 或 `BFG Repo-Cleaner` 扫描 Git 历史中是否残留 `.env` 文件
- 若发现历史泄露，将所有已泄露的密钥标记为作废，并在代码中加入黑名单校验
- 旧的硬编码开发密钥 `dev-xiaozixi-not-for-production-use-only` 仅在 `PRODUCTION=false` 时生效

**D1.2 — Redis 存储迁移**
- `auth.py` 中的 `_login_attempts` 字典改为从 Redis 读写，key 格式 `login_attempts:{username}`
- `rate_limit.py` 中的 `_requests` 字典改为从 Redis 读写，使用滑动窗口或令牌桶（Redis 原生支持）
- Redis 不可用时（开发环境未安装 Redis），降级为内存存储并打印 warn 日志
- 复用已有的 `cache.py` 中的 Redis 连接逻辑，统一 Redis 连接管理

**D1.3 — 环境配置标准化**
- 生产环境必须设置 `PRODUCTION=true`，否则视为开发环境
- 生产环境下：禁用 `/docs`、禁用 `--reload`、启用结构化日志、隐藏 `print()` 输出
- 开发环境下：启用热重载、启用 Swagger、允许开发密钥
- `ecdict.db` 从 `.gitignore` 排除，在 `startup_event` 中检查文件是否存在，不存在则自动下载

### Sprint 2 决策

**D2.1 — 数据库迁移方案**
- 使用 Alembic 管理数据库迁移脚本（替代手写的 `migrations/` 目录下脚本）
- 迁移策略：
  1. 在开发环境先完成 PostgreSQL 适配和全量测试
  2. 提供 SQLite → PostgreSQL 的数据导出/导入脚本
  3. 生产切换窗口：通知用户停机维护（预计 < 30 分钟）
- `database.py` 中保留 SQLite 的回退支持（`PRODUCTION=false` 时可用 SQLite）
- 连接池配置：生产环境 min=5, max=20；开发环境 min=1, max=5

**D2.2 — main.py 拆分**
- 提取以下路由到独立模块：
  - `auth_routes.py` — 登录、注册、密码修改、Token 续期
  - `user_routes.py` — 用户 CRUD（管理员）
  - `backup_routes.py` — 备份管理（已在 `backup.py` 有部分逻辑，整合）
  - `schedule_routes.py` — 课程表管理
  - `homework_routes.py` — 作业管理
  - `daily_tasks_routes.py` — 每日任务
  - `feynman_routes.py` — 费曼笔记
  - `learning_stats_routes.py` — 学习统计
- 每个模块使用 `APIRouter(prefix="/api/...", tags=["..."])`
- `main.py` 仅保留：app 初始化、中间件注册、`app.include_router()` 集中注册、启动事件
- 工具函数（`hash_password`、`verify_password`、`record_user_activity`）提取到 `utils.py`

**D2.3 — 路由注册契约**
```python
# main.py 的最终形态参考
app.include_router(auth_routes.router)
app.include_router(user_routes.router)
app.include_router(ai_api.router)
app.include_router(wrong_questions_api.router)
# ... 每个模块 self-register
```

### Sprint 3 决策

**D3.1 — 前端组件拆分原则**
- 单文件不超过 500 行（约 15KB）
- 拆分边界：按 UI 区域（面板、列表、表单、对话框）+ 业务逻辑（数据获取、状态管理）
- 新增 `composables/` 目录下的组合式函数来复用逻辑
- 示例：`StudentPractice.vue` 拆为：
  - `PracticeContainer.vue` — 容器组件
  - `PracticeQuestionCard.vue` — 题目卡片
  - `PracticeAnswerInput.vue` — 答案输入区
  - `PracticeResultPanel.vue` — 结果展示面板
  - `PracticeHistoryList.vue` — 练习历史
  - `usePractice.js` — 练习逻辑 composable

**D3.2 — 前端 API 层拆分**
- 按业务模块创建独立文件：
  - `api/auth.js` — 登录、注册、Token 刷新
  - `api/users.js` — 用户管理
  - `api/questions.js` — 题库
  - `api/wrong-questions.js` — 错题本
  - `api/review.js` — 复习管理
  - `api/ai.js` — AI 辅助
  - `api/english.js` — 英语学习
  - `api/admin.js` — 管理端
  - `api/homework.js` — 作业
- 保留 `api/index.js` 作为 axios 实例创建和拦截器配置的统一入口
- 各模块文件从 `index.js` 导入 axios 实例

**D3.3 — 异常处理规范**
- 替换裸 `except Exception`（163 处）为：
  - 业务层：`BusinessException`（已有）及其子类
  - 数据层：`SQLAlchemyError`（已有处理器）
  - 网络层：`httpx.HTTPError`、`ConnectionError`
  - AI 调用：`AIServiceException`（新增）
  - 未知异常：保留兜底 `except Exception`，但必须记录完整 traceback 和请求上下文
- 新增 `AIServiceException`，包含 provider、model、latency_ms 等上下文信息

**D3.4 — 命名歧义消除**
- `backend/models.py` → 重命名为 `backend/db_models.py`
- `backend/models/` → 保持不变（AI 模型文件）
- 所有 `import models` 改为 `import db_models`（或 `from database import Base` 直接引用）

### 通用决策

**D4.1 — 分支策略**
- `main` — 生产就绪代码，只接受 PR 合并
- `develop` — 开发主线
- `feature/*` — 功能分支，从 `develop` 分出
- `hotfix/*` — 紧急修复，从 `main` 分出
- 所有合并到 `main` 的 PR 必须通过 CI 测试

**D4.2 — 备份加密**
- 备份文件使用 AES-256-GCM 加密
- 加密密钥从环境变量 `BACKUP_ENCRYPTION_KEY` 读取
- 备份元数据（不含用户密码哈希）以明文 JSON 存储，便于快速查看

---

## Testing Decisions

### 测试原则
- 只测试外部行为（输入/输出），不测试实现细节
- 优先覆盖核心业务路径：错题 CRUD、复习调度、AI 解析、用户认证
- AI 调用使用 mock，避免消耗 API 费用
- 数据库测试使用临时 SQLite 文件（已有 `conftest.py` 中的模式）

### 新增测试模块

| 模块 | 测试重点 | 参考先例 |
|------|---------|---------|
| `test_security.py` | JWT 过期/无效/伪造、登录锁定、限流、权限检查 | `test_auth.py` |
| `test_redis_fallback.py` | Redis 不可用时的降级行为 | `conftest.py` 的 test_app fixture |
| `test_backup_encryption.py` | 备份加密/解密、密钥管理 | `test_review.py` |
| `test_pg_migration.py` | PostgreSQL 数据完整性、迁移脚本 | 新增 |

### 需要改造的测试

| 文件 | 改造内容 |
|------|---------|
| `test_ai.py` | 所有 AI 调用改为 mock，已有 `AIAnalysisResult` 提供统一响应格式 |
| `test_review.py` | 时间相关测试使用 `freezegun` 固定时间 |

### 测试覆盖率目标
- 核心业务路径：≥ 80%
- 工具函数：≥ 90%
- 异常处理路径：≥ 60%

---

## Out of Scope

以下内容**不在**本次 PRD 范围内：

1. **新增业务功能**：本次改造聚焦于健康度提升，不新增任何面向用户的功能。
2. **EnglishPlayer 恢复或重写**：Electron 播放器模块已独立出去，本次仅更新文档说明其状态。
3. **前端 UI 重新设计**：不改动视觉风格，仅做组件拆分。
4. **引入微服务架构**：保持单体应用架构，仅做内部模块化。
5. **CI/CD 流水线搭建**：本次仅定义分支策略，CI 搭建放在后续 PRD。
6. **性能压测和优化**：数据库迁移后会自然改善，但不专门做性能调优。
7. **国际化 (i18n)**。
8. **移动端适配**。

---

## Further Notes

### 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| 数据库迁移导致数据丢失 | 严重 | 迁移前做全量备份，提供回滚脚本，先在 staging 环境验证 |
| JWT 密钥轮换导致所有用户被迫重新登录 | 中等 | 提供过渡期（新旧密钥同时有效 24 小时） |
| 组件拆分引入 bug | 中等 | 拆分前后跑相同的 E2E 测试，确保行为一致 |
| `models.py` 重命名导致大量 import 错误 | 低 | 使用 IDE 的重构功能批量替换，或先创建别名兼容 |

### 预估工作量

| Sprint | 内容 | 预估工时 |
|--------|------|---------|
| Sprint 1 | 安全 & 稳定（5 个 Story） | 3-5 人天 |
| Sprint 2 | 架构升级（4 个 Story） | 5-8 人天 |
| Sprint 3 | 偿还技术债（10 个 Story） | 8-12 人天 |
| **合计** | **19 个 Story** | **16-25 人天** |

### 成功标准

1. Sprint 1 完成：JWT 密钥已轮换，Git 历史已审计，限流和锁定在多 worker 下正确生效。
2. Sprint 2 完成：数据库迁移至 PostgreSQL，`main.py` < 200 行（仅剩 app 初始化和注册）。
3. Sprint 3 完成：所有 Vue 组件 < 500 行，前端 API 模块化，异常处理可追踪。

---

**文档结束**
