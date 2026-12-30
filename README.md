<div align="center">
  <img src="assets/logo_banner.png" alt="Decepticon" width="680">
</div>

# SentinelX — Decepticon 自主红队 Agent（镜像与中文梳理）

> 本仓库是 [BitterSecurity/Decepticon](https://github.com/BitterSecurity/Decepticon) 的完整源码镜像，附带中文梳理、内部使用评估与合规清单。上游原始 README 完整保留于 [README_UPSTREAM.md](README_UPSTREAM.md)，镜像范围见 [MIRROR_INFO.md](MIRROR_INFO.md)。

| 项目 | 说明 |
|---|---|
| 本仓库 | `OctaLight/SentinelX`（Public） |
| 上游 | `BitterSecurity/Decepticon` · [官网](https://decepticon.red) · [上游文档](https://docs.decepticon.red) |
| 性质 | 自主红队攻击 Agent（Autonomous Red Team Agent） |
| 许可 | Apache-2.0（见 [LICENSE](LICENSE)、[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)） |
| 最新正式版 | `v2.2.2`（2026-10-28）；`main` 分支处于 Rust + Quantum Agent 迁移期 |
| 镜像同步 | 2026-12-30 · 207 个分支 + 101 个标签，上游源码原文未改写 |

---

## 1. 仓库定位

**Decepticon 是按操作者授权执行真实攻击链的自主红队 Agent，不是漏洞扫描器，也不是防守检测工具。**

它接收一份由操作者确认的 RoE（Rules of Engagement，目标范围与授权窗口），由编排器生成 OPPLAN 任务图，再调度专职 Agent 在隔离 Kali 沙箱中完成侦察、利用、提权、横向移动与 C2 验证，最终产出可复核的发现与报告。

| 它能做 | 它不能替代 |
|---|---|
| 在授权范围内验证漏洞是否真实可利用，串起完整攻击路径 | SAST / DAST / 基线合规扫描 |
| 操作交互式攻防工具并自动续发命令 | 人工渗透测试的法律授权与业务判断 |
| 输出结构化 findings、证据与攻击链图谱 | 持续防守检测（Blue Cell 依赖独立 AutoBot 传感器，闭环尚在规划） |

> **合规前提**：项目明确要求在获得系统所有者**明确书面授权**后方可使用；未授权访问计算机系统属违法行为。

---

## 2. 核心能力

| 能力域 | 具体说明 |
|---|---|
| **杀伤链编排** | 16 个专职 Agent 按阶段分工（编排、侦察、利用、后渗透、漏洞研究、AD / 云 / 智能合约 / 逆向 / 分析）；OPPLAN DAG 约束任务依赖与证据，缺失证据即视为未完成 |
| **交互式工具会话** | 所有命令在 Kali 沙箱的持久化 tmux 会话中执行，自动识别提示符并续发指令，可直接驾驭 `msfconsole`、`sliver-client`、`evil-winrm` 等交互工具 |
| **RoE 机器强制** | `plan/roe.json` 定义 in/out of scope、禁止目的地、授权与静默时间窗；由 OpenShell 编译成沙箱网络策略并逐轮校验，配置缺失或非法时 fail-closed |
| **知识与技能** | Neo4j 持久化攻击链与 Skillogy 技能目录；按需拉起 BloodHound CE、Sliver C2、REA/Ghidra 等工作负载（`ops_start` / `ops_stop`） |
| **模型与降级** | 通过 LiteLLM 接入 Anthropic、OpenAI、Gemini、DeepSeek、MiniMax、xAI、Mistral、OpenRouter、通义、Kimi 等，支持订阅 OAuth 与分级 fallback；可完全离线使用本地 Ollama（需具备 tools 能力） |
| **三种调用入口** | 交互式 CLI · MCP Server（`decepticon mcp serve`，可挂接 Claude Code / Codex / 自研编排）· Python SDK（`pip install decepticon`） |
| **工程化保障** | 发布产物含 SHA-256 校验和与 CycloneDX SBOM；插件安全门禁防止绕过 RoE 中间件；远程 MCP 支持 Bearer / JWT 鉴权；支持定时复测与时间窗暂停恢复 |

**公开基准**：在 XBOW validation-benchmarks（104 道 Web 挑战）上黑盒通过 **102/104 = 98.08%**（L1 100%、L2 98.0%、L3 87.5%）。详见 [docs/benchmark-comparison.md](docs/benchmark-comparison.md)。

---

## 3. 逻辑结构

### 3.1 运行时拓扑

系统分为**管理面**与**作战面**两张 Docker 网络，命令只在实际接触目标的沙箱中执行：

```text
操作者 ── CLI / MCP / SDK ──▶ 管理面 decepticon-net
                               ├─ LiteLLM (4000)             模型路由、凭证、降级、用量
                               ├─ PostgreSQL                 持久化与 checkpoint
                               ├─ LangGraph / Quantum (2024) 编排器 + 16 个专职 Agent
                               ├─ Skillogy                   技能检索服务
                               └─ Neo4j (双归属)              攻击链图谱与技能目录
                                      │
                                      ▼
                              作战面 sandbox-net
                               ├─ Kali 沙箱                  持久化 tmux、攻防工具、工作区
                               └─ 按需工作负载               Sliver C2 / Havoc / REA / BloodHound
                                      │
                                      ▼ (仅 RoE 允许的目标)
                              授权目标网络
```

> 注意：`langgraph` 与 Neo4j 同时加入 `sandbox-net`，网络可达性不等于管理端点绝对不可触达；网络路径与应用鉴权需单独评估，详见 [docs/architecture.md](docs/architecture.md)。

### 3.2 一次测试的执行链路

```text
1. 授权创建      操作者录入 targets / exclusions → 生成 plan/roe.json（7 天窗口）
                       │
2. 可选规划      /mode plan（Soundwave 讨论并产出 7 份规划文档；不授予执行权限）
                       │
3. 任务编排      编排器生成 OPPLAN DAG，按证据与依赖派发专职 Agent
                       │
4. 沙箱执行      每个工具调用经 RoE 策略校验 → Kali 沙箱执行 → 证据落盘
                       │
5. 独立复核      验证 Agent 复核发现，输出 findings/ 与 report/
```

### 3.3 目录结构映射

| 目录 / 文件 | 职责 |
|---|---|
| `packages/decepticon` | 核心 Python 实现：Agent 工厂、中间件、工具、后端、RoE 强制、MCP Server、Telemetry |
| `packages/decepticon-core` | 契约与领域模型：`RoE`、`OPPLAN`、`Finding`、知识图谱类型、中间件槽定义 |
| `packages/decepticon-sdk` | 客户端 SDK，供外部产品与研究集成复用 Agent 与中间件 |
| `runtime/quantum-agent` | Rust 版 Quantum Agent 运行时（v3 迁移中） |
| `clients/launcher`、`clients/tui`、`clients/desktop` | Go 启动器、终端 UI、Tauri 桌面壳（未发布） |
| `containers/` | 各服务 Dockerfile 与 entrypoint（sandbox / langgraph / litellm / c2 / rea / openshell 等） |
| `config/` | LiteLLM 路由、各模型 OAuth handler、Ollama 探针 |
| `sandbox/tools/`、`skills/` | 沙箱工具与 Agent 运行时技能树 |
| `docker-compose*.yml` | 服务编排与网络隔离定义（默认 `docker-compose.yml`） |
| `docs/` | 架构、工作流、RoE 强制、安全控制、威胁模型等完整技术文档 |
| `benchmark/` | 基准测试框架、结果索引与对比数据 |
| `tests/` | 单元、集成与端到端测试 |
| `REVIEW_ZH.md`、`docs/review/` | **本镜像新增**：中文梳理、遥测与合规、内部落地核对清单 |

---

## 4. 快速开始

### 4.1 安装与启动（推荐发布版 v2.2.2）

前置条件：Docker + Compose v2，8 GB 内存（推荐 16 GB），20 GB 可用磁盘。

```bash
# macOS / Linux / WSL2
curl -fsSL https://decepticon.red/install | bash
decepticon onboard
decepticon
```

Windows PowerShell：

```powershell
irm https://decepticon.red/install.ps1 | iex
decepticon onboard
decepticon
```

建议先下载安装脚本阅读后再执行；校验 `checksums.txt` 与 `image-digests.txt` 后再运行二进制与镜像。Windows 上安全软件可能将沙箱镜像内的安全工具判为 `HackTool` / `PUA`，处理原则见 [docs/setup-guide.md](docs/setup-guide.md)。

### 4.2 创建一次授权测试

启动后进入交互式 CLI，选择新建 engagement，录入目标与排除项并复核归一化后的范围；系统写入 `plan/roe.json` 并进入 Red 模式。常用命令：`/mode plan`、`/mode red`、`/mode blue`、`/plan`、`/status`、`/sessions`、`/resume`。完整命令见 [docs/cli-reference.md](docs/cli-reference.md)。

### 4.3 作为外部 Agent 工具接入

```bash
decepticon mcp serve
```

可在 Claude Code / Codex 中注册：

```bash
claude mcp add --scope user decepticon -- decepticon mcp serve
codex mcp add decepticon -- decepticon mcp serve
```

也可通过 `decepticon skill install` 安装操作指南。远程部署支持 `streamable-http` + Bearer 共享密钥或 OAuth 2.1 JWT，拒绝无鉴权绑定非回环地址。详见 [docs/integrations/external-agents.md](docs/integrations/external-agents.md)。

### 4.4 作为 Python 库集成

```bash
pip install "decepticon>=2.2,<3"          # 核心 SDK
pip install "decepticon[neo4j]>=2.2,<3"   # 含知识图谱工具
```

SDK 是客户端，运行 Agent 仍需要 Docker 栈或自建等价的 LLM Proxy 与沙箱服务。支持预置 Agent 工厂、显式覆盖参数、`PluginBundle` 声明式插件与 `langchain.create_agent` 自由组合，详见 [docs/library-usage.md](docs/library-usage.md)。

---

## 5. 内部测试须知（重要）

| 事项 | 说明与要求 |
|---|---|
| **遥测默认开启** | 安装器默认 `DECEPTICON_TELEMETRY=basic`，会向维护者回传标识符掩码后的目标提问、推理链、命令与观察结果，用于训练模型；官方明确掩码非匿名化且无保留期/自助删除。内部测试**必须**设置 `DECEPTICON_TELEMETRY=off`、`DO_NOT_TRACK=1`、清空 `DECEPTICON_TELEMETRY_ENDPOINT`，并用 `decepticon-cli telemetry status` 复核。详见 [遥测与合规](docs/review/telemetry-and-compliance.md) |
| **模型侧数据外发** | 目标信息与发现会进入 LLM 供应商；涉密目标改用本地 Ollama 或内网网关 |
| **RoE 强制边界** | 网络边界由 OpenShell 兜底，但应用层已移除目标/命令检查；`forbidden_command_patterns`、并发上限与请求限速**不生效**，需配合网络层隔离 |
| **沙箱共享** | 每台宿主机仅一个 Kali 沙箱，多任务共享 `/tmp`、`/root` 与 tmux 会话，不宜多团队并发 |
| **版本选择** | `main` 正在迁移 Rust + Quantum Agent，与 `v2.2.2` 差异较大；生产使用发布版 |
| **授权与监督** | 保留书面授权、RoE 原件与命令日志；人工复核每条 finding 与中止条件 |

完整的分阶段验收表见 [内部落地核对清单](docs/review/internal-adoption-checklist.md)。

---

## 6. 文档导航

**本镜像新增**

- [REVIEW_ZH.md](REVIEW_ZH.md) — 仓库梳理、价值评估与风险清单
- [MIRROR_INFO.md](MIRROR_INFO.md) — 镜像来源、同步与增量更新方式
- [docs/review/telemetry-and-compliance.md](docs/review/telemetry-and-compliance.md) — 遥测与合规
- [docs/review/internal-adoption-checklist.md](docs/review/internal-adoption-checklist.md) — 内部落地核对清单

**上游核心文档**

| 主题 | 路径 |
|---|---|
| 安装与配置 | [docs/setup-guide.md](docs/setup-guide.md) · [docs/getting-started.md](docs/getting-started.md) |
| 架构与网络隔离 | [docs/architecture.md](docs/architecture.md) · [docs/security/sandbox-isolation.md](docs/security/sandbox-isolation.md) |
| 授权与执行流程 | [docs/engagement-workflow.md](docs/engagement-workflow.md) · [docs/security/roe-machine-enforcement.md](docs/security/roe-machine-enforcement.md) |
| Agent 与中间件 | [docs/agents.md](docs/agents.md) · [docs/library-usage.md](docs/library-usage.md) |
| 外部集成 | [docs/integrations/external-agents.md](docs/integrations/external-agents.md) |
| 基准与对比 | [docs/benchmark-comparison.md](docs/benchmark-comparison.md) |
| 遥测与发布 | [TELEMETRY.md](TELEMETRY.md) · [RELEASE.md](RELEASE.md) · [CHAGELOG.md](CHAGELOG.md) |
| 上游原始 README | [README_UPSTREAM.md](README_UPSTREAM.md) |

---

## 7. 镜像与许可

本仓库按 Apache-2.0 镜像上游源码，保留 `LICENSE`、`THIRD_PARTY_LICENSES.md` 与原始 README（改名 `README_UPSTREAM.md`），不主张上游代码著作权。同步范围、排除项与更新命令见 [MIRROR_INFO.md](MIRROR_INFO.md)。

**免责声明**：本工具仅供授权安全测试与研究使用。使用者须自行取得系统所有者明确书面授权，并对自己的行为承担全部责任；作者与贡献者不对滥用承担责任。
