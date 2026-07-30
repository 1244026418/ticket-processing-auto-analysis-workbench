# AI 工单处理工作台

一个可直接演示完整主流程的 AI 工单 MVP。默认通过 OpenAI 兼容接口调用 `deepseek-v4-flash`，并使用本地规则完成风险校验和自动化准入。后端使用 Python 3.8、FastAPI 与 SQLite，前端使用 Vue 3、组合式 API、Tailwind CSS 和 Lucide 图标。

## 已实现功能

- 创建工单、查看列表、组合筛选、搜索与详情抽屉
- 在前端输入 DeepSeek API 密钥、测试连接并切换 DeepSeek/本地规则模式
- 调用 `deepseek-v4-flash` 输出分类、优先级、摘要、置信度、证据和建议处理团队
- DeepSeek Schema、信息完整性、风险规则、模型与规则一致性四类补充验证
- 自动处理建议，以及信息不足时的补充信息/人工接管建议
- 人工修改 AI 结论、确认并应用分类与优先级
- 更新工单状态，并记录完整审计时间线
- AI 分析中心：待复核、低置信度、可自动处理和全部分析队列
- 8 条演示工单，其中包含高置信度自动退款和低置信度物流投诉样例

## 快速启动

环境要求：Python 3.8+、Node.js 18+。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Set-Location frontend
npm install
npm run build
Set-Location ..

python -m uvicorn backend.app.main:app --reload
```

打开 [http://127.0.0.1:8000](http://127.0.0.1:8000)。API 文档位于 [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)。

进入页面后：

1. 点击右上角“配置 DeepSeek”或左侧“AI 接入设置”。
2. 输入自己的 DeepSeek API 密钥，点击“测试连接”，然后保存设置。
3. 打开一张工单，点击“使用 DeepSeek 分析”。

密钥只保留在当前页面内存中，并通过 `X-DeepSeek-API-Key` 请求头发送给本机后端代理。密钥不会写入源码、数据库、日志、`localStorage` 或构建产物，刷新页面后需要重新输入。

已经安装依赖后，也可以在项目根目录运行：

```powershell
.\start.ps1
```

前端开发模式使用 Vite 代理 API：

```powershell
# 终端 1
python -m uvicorn backend.app.main:app --reload

# 终端 2
Set-Location frontend
npm run dev
```

开发页面地址为 [http://127.0.0.1:5173](http://127.0.0.1:5173)。

## 测试

```powershell
python -m pytest
```

当前测试覆盖 8 项：规则分析器高/低置信度分支、DeepSeek 请求与结构化解析、上游安全错误、密钥不落库，以及创建、查询、分析、人工修改、确认应用、状态流转和统计的完整 API 流程。自动测试使用 MockTransport，不消耗真实 API 额度。

## AI 分析与验证思路

1. DeepSeek 语义分析：后端将工单作为不可信 JSON 数据发送给 `deepseek-v4-flash`，通过系统提示限定分类、优先级和自动处理边界。
2. 结构化校验：要求模型返回 JSON Object，再通过 Pydantic 严格校验枚举、长度、置信度范围和必填字段；不合规时返回明确错误，不伪装成功。
3. 本地补充验证：规则引擎提取订单号、金额和风险信号，重新判断缺失信息，并对模型分类做交叉验证。
4. 自动化准入：只有 DeepSeek 与规则结论一致、双方都允许自动处理、字段完整且无风险信号时，才展示“适合自动处理”。
5. 人工闭环：分析先进入“待复核”，客服可以修改并记录备注；确认后才将分类和优先级应用到工单。自动处理仅提供建议，不真实执行资金或账号操作。
6. 离线模式：前端可显式切换到本地规则分析，不会在 DeepSeek 失败时静默冒充模型结果。

DeepSeek 客户端在 `backend/app/deepseek.py`，规则验证在 `backend/app/analyzer.py`，持久化和审计逻辑在 `backend/app/database.py`。

可选环境变量：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | OpenAI 兼容 Base URL |
| `DEEPSEEK_MODEL` | `deepseek-v4-flash` | 分析模型 |
| `DEEPSEEK_TRUST_ENV_PROXY` | `false` | 是否让 `httpx` 读取系统代理 |
| `TICKET_DB_PATH` | `data/tickets.db` | SQLite 文件路径 |

## 主要 API

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `GET` | `/api/ai/config` | 获取 DeepSeek 模型与连接配置 |
| `POST` | `/api/ai/verify` | 使用请求头中的临时密钥测试连接 |
| `GET` | `/api/tickets` | 查询工单列表 |
| `POST` | `/api/tickets` | 创建工单 |
| `GET` | `/api/tickets/{id}` | 获取详情、AI 结果和事件 |
| `POST` | `/api/tickets/{id}/analyze` | 使用 `deepseek` 或 `rules` 模式分析 |
| `PATCH` | `/api/tickets/{id}/analysis` | 人工修改分析结果 |
| `POST` | `/api/tickets/{id}/analysis/confirm` | 确认并应用建议 |
| `PATCH` | `/api/tickets/{id}/status` | 更新工单状态 |
| `GET` | `/api/stats` | 获取工作台统计 |

## 数据与目录

```text
backend/
  app/
    analyzer.py      # 规则分析、证据与补充验证
    deepseek.py      # DeepSeek 调用、Schema 校验与规则融合
    database.py      # SQLite 数据访问、种子数据、审计事件
    main.py          # FastAPI 路由与静态前端托管
    schemas.py       # 请求参数校验
  tests/             # 分析器与 API 测试
frontend/
  src/
    components/      # 侧栏、统计、表格、详情、AI 面板、弹窗
    App.vue           # 页面状态和完整交互流程
data/tickets.db       # 首次启动自动创建，不纳入版本控制
```

默认数据库为 `data/tickets.db`。可以通过环境变量 `TICKET_DB_PATH` 指定其他 SQLite 文件；空数据库首次启动时会自动写入演示数据。
