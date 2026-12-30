# SentinelX

自主红队攻击 Agent 的源码镜像与中文梳理，内置启动时的上游更新检查与交互同步机制。

## 1. 定位

按操作者授权的 RoE（目标范围与时间窗）生成 OPPLAN 任务图，调度专职 Agent 在隔离 Kali 沙箱中完成侦察、利用、提权、横向移动与 C2 验证，产出可复核的证据与报告。

| 能做 | 不能替代 |
|---|---|
| 验证漏洞是否真实可利用、串起完整攻击链 | SAST / DAST / 基线合规扫描 |
| 操作交互式攻防工具并自动续发命令 | 法律授权与人工业务判断 |
| 输出结构化 findings、证据与攻击链图谱 | 持续防守检测（Blue Cell 闭环尚在规划） |

> 仅在取得系统所有者**明确书面授权**后使用；未授权访问属违法行为。

## 2. 核心能力

| 能力域 | 说明 |
|---|---|
| 杀伤链编排 | 16 个专职 Agent 分工协作，OPPLAN DAG 约束依赖与证据，缺证据即视为未完成 |
| 交互式会话 | Kali 沙箱持久化 tmux，自动识别提示符，可驾驭 `msfconsole`、`sliver-client`、`evil-winrm` |
| RoE 机器强制 | `plan/roe.json` 编译为 OpenShell 网络策略，逐轮校验，配置缺失即 fail-closed |
| 知识与技能 | Neo4j 攻击链图谱、Skillogy 技能目录，按需拉起 Sliver / BloodHound / REA 等工作负载 |
| 模型接入 | LiteLLM 统一路由与降级，支持主流云模型及完全离线的本地 Ollama |
| 调用入口 | 交互式 CLI · MCP Server · Python SDK |
| 工程保障 | SHA-256 校验、CycloneDX SBOM、插件安全门禁、远程 MCP Bearer / JWT 鉴权 |

公开基准：XBOW validation-benchmarks 104 题通过 **102/104（98.08%）**，见 [基准对比](docs/benchmark-comparison.md)。

## 3. 逻辑结构

```text
操作者 ─ CLI / MCP / SDK ─▶ 管理面 decepticon-net
                            ├─ LiteLLM            模型路由、降级、用量
                            ├─ PostgreSQL         持久化与 checkpoint
                            ├─ LangGraph / Quantum 编排器 + 16 个 Agent
                            ├─ Skillogy           技能检索
                            └─ Neo4j（双归属）      攻击链图谱
                                   ▼
                            作战面 sandbox-net
                            ├─ Kali 沙箱           持久化 tmux、攻防工具
                            └─ 按需工作负载        Sliver C2 / Havoc / REA / BloodHound
                                   ▼ (仅 RoE 允许目标)
                            授权目标网络
```

执行链路：`授权创建 roe.json` → `可选 /mode plan` → `编排器生成 OPPLAN DAG` → `RoE 校验后沙箱执行并落盘证据` → `独立复核输出 findings/ 与 report/`。

| 目录 | 职责 |
|---|---|
| `packages/decepticon`、`decepticon-core`、`decepticon-sdk` | 核心实现、领域契约、客户端 SDK |
| `runtime/quantum-agent` | Rust 版 Quantum Agent（v3 迁移中） |
| `clients/`、`containers/`、`config/` | 启动器与 UI、服务 Dockerfile、模型路由配置 |
| `sandbox/tools/`、`skills/`、`docker-compose*.yml` | 沙箱工具、技能树、服务与网络隔离编排 |
| `docs/`、`benchmark/`、`tests/` | 技术文档、基准、测试 |
| `REVIEW_ZH.md`、`docs/review/` | 本镜像新增：中文梳理与合规清单 |

> `langgraph` 与 Neo4j 同时加入 `sandbox-net`，网络可达性不代表管理端点绝对不可触达，详见 [架构说明](docs/architecture.md)。

## 4. 启动检查与上游同步

启动入口会先检查 `BitterSecurity/Decepticon` 的 `main` 分支与标签，列出新提交数及涉及的能力目录，然后询问是否结合上游能力同步更新；选择同步时会自动保留本地中文文档与启动工具，并把上游最新 README 写入 `README_UPSTREAM.md`。

```bash
bash scripts/start.sh                        # 启动并检查上游，有更新时交互询问
bash scripts/start.sh --sync                 # 强制检查并询问同步
python scripts/sentinelx_startup.py --check        # 仅检查，不提示同步
python scripts/sentinelx_startup.py --sync -y --push # 非交互同步并推送当前分支与标签
python scripts/sentinelx_startup.py --sync-refs     # 镜像上游全部分支与标签（不含本仓库 main）
```

同步前要求工作区干净；Windows 对应 `scripts\start.cmd`。常用环境变量：`SENTINELX_NO_CHECK=1` 跳过检查，`SENTINELX_CHECK_INTERVAL`（小时，默认 24），`SENTINELX_AUTO_SYNC=1` 自动同步，`SENTINELX_AUTO_PUSH=1` 同步后推送，`SENTINELX_SYNC_ALL_REFS=1` 镜像全量分支，`SENTINELX_START_CMD` 自定义后续启动命令。

仓库另含定时工作流 `.github/workflows/sentinelx-upstream-check.yml`：每日检查并在有更新时创建待同步 Issue，也可手动触发 `sync-pr` 生成同步 PR 由维护者决定是否合并。

## 5. 快速开始

前置：Docker + Compose v2，8 GB 内存（推荐 16 GB），20 GB 磁盘。

```bash
curl -fsSL https://decepticon.red/install | bash   # 建议先下载阅读并校验 checksums.txt
decepticon onboard && decepticon                   # 交互式 CLI（Windows 用 install.ps1）
decepticon mcp serve                               # 作为外部 Agent 的 MCP 工具
pip install "decepticon>=2.2,<3"                   # Python SDK（仍需 Docker 运行时）
```

启动后新建 engagement，录入目标与排除项，系统写入 `plan/roe.json` 并进入 Red 模式。详见 [入门指南](docs/getting-started.md)、[MCP 集成](docs/integrations/external-agents.md)、[SDK 用法](docs/library-usage.md)。

## 6. 内部测试须知

| 事项 | 要求 |
|---|---|
| 遥测默认开启 | 安装器默认 `DECEPTICON_TELEMETRY=basic`，回传掩码后的提问、推理链、命令与观察结果且掩码非匿名化；内部测试须设 `DECEPTICON_TELEMETRY=off`、`DO_NOT_TRACK=1`、清空 endpoint 并复核 |
| 模型侧外发 | 涉密目标改用本地 Ollama 或内网网关 |
| RoE 边界 | 网络边界由 OpenShell 兜底，应用层命令检查与限速不生效，需配合网络隔离 |
| 沙箱与版本 | 每台宿主机仅一个共享 Kali 沙箱；`main` 处于 Rust + Quantum 迁移期，生产用发布版 |
| 授权监督 | 保留书面授权、RoE 原件与命令日志，人工复核每条 finding |

详见 [遥测与合规](docs/review/telemetry-and-compliance.md) 与 [内部落地核对清单](docs/review/internal-adoption-checklist.md)。

## 7. 文档与许可

- 本镜像新增：[REVIEW_ZH.md](REVIEW_ZH.md) · [MIRROR_INFO.md](MIRROR_INFO.md) · [docs/review/](docs/review/)
- 上游核心：[安装配置](docs/setup-guide.md) · [架构](docs/architecture.md) · [授权流程](docs/engagement-workflow.md) · [RoE 强制](docs/security/roe-machine-enforcement.md) · [原始 README](README_UPSTREAM.md)

按 Apache-2.0 镜像上游源码，保留 [LICENSE](LICENSE) 与 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)，不主张上游代码著作权。仅供授权安全测试与研究；使用者须自行取得书面授权并承担全部责任。
