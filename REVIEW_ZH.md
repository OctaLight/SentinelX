# Decepticon 中文梳理与内部使用评估

> 本仓库是 [BitterSecurity/Decepticon](https://github.com/BitterSecurity/Decepticon) 的完整源码镜像（保留全部分支与标签），并附加中文梳理与评估文档。
> 上游源码与文档均保持原样；原始 README 完整保留为 [README_UPSTREAM.md](README_UPSTREAM.md)，根目录 `README.md` 为本镜像的规范化中文说明与导航。镜像说明见 [MIRROR_INFO.md](MIRROR_INFO.md)。
> 梳理日期：2026-12-30 · 对应上游 `main` 与最新正式版 `v2.2.2`。

---

## 1. 一句话定位

**Decepticon 是一个自主红队攻击 Agent（Autonomous Red Team Agent），不是漏洞扫描器，也不是防守检测工具。**
它按操作者批准的 RoE（Rules of Engagement）与 OPPLAN 执行真实攻击链：侦察 → 利用 → 提权 → 横向移动 → C2，并产出结构化发现与报告。

---

## 2. 仓库基本信息

| 项目 | 内容 |
|---|---|
| 上游 | `BitterSecurity/Decepticon` |
| 许可 | Apache-2.0 |
| 语言与栈 | Python（LangGraph / Deep Agents / LiteLLM）+ Go 启动器 + Rust（v3 迁移中） |
| 社区 | 约 30.9k stars / 5.4k forks / 110 open issues；最近提交 2026-12-30 |
| 最新发布 | `v2.2.2`（2026-10-28），提供各平台 CLI 二进制与 Docker Compose 栈 |
| 默认安装依赖 | Docker + Compose v2；8 GB 内存（推荐 16 GB）；10 GB 磁盘（推荐 20 GB）；约 2 GB 镜像 |
| 免责声明 | 必须获得系统所有者明确书面授权后方可使用，未授权访问违法，作者不承担滥用责任 |

---

## 3. 核心能力

| 能力 | 说明 |
|---|---|
| 真实杀伤链 | 16 个专职 Agent 按 kill chain 阶段分工，每个目标独立上下文；OPPLAN DAG 管理依赖与证据 |
| 交互式工具会话 | 在 Kali 沙箱内用持久化 tmux 运行 `msfconsole`、`sliver-client`、`evil-winrm` 等交互式工具，自动识别提示符并续发命令 |
| RoE 机器强制 | `plan/roe.json` 定义 in/out of scope、禁止目的地、授权/静默时间窗；由 OpenShell 编译为沙箱网络策略，缺失即 fail-closed |
| 知识图谱 | Neo4j 持久化攻击链与 Skillogy 技能目录；支持按需拉起 BloodHound CE、Sliver C2、REA/Ghidra 等工作负载 |
| 模型灵活 | Anthropic / OpenAI / Gemini / DeepSeek / MiniMax / xAI / Mistral / OpenRouter / 通义 / Kimi 等，支持 Claude/ChatGPT 订阅 OAuth，也支持本地 Ollama |
| 多入口调用 | 交互式 CLI · MCP Server（`decepticon mcp serve`）· Python SDK（`pip install decepticon`） |
| 蓝队侧（实验性） | `/mode blue` 依赖独立的 [AutoBot](https://github.com/BitterSecurity/AutoBot) 传感器；"攻击→防守→验证"闭环仍属规划 |

---

## 4. 架构概览

```
管理面 decepticon-net                    作战面 sandbox-net
┌─────────────────────────────┐          ┌──────────────────────────┐
│ LiteLLM (4000) 模型网关      │          │ Kali 沙箱（持久化 tmux）  │
│ PostgreSQL 持久化            │          │ 可选 Sliver C2 / REA     │
│ LangGraph / Quantum (2024)  ├──────────┤ 目标网络（仅 RoE 允许）    │
│ Skillogy 技能服务            │          └──────────────────────────┘
│ 可选的 Blue 本地传感器        │
└──────────────┬──────────────┘
               │ 双归属
        Neo4j 知识图谱
```

- **发布版 v2.2.2**：Python LangGraph 运行时（`decepticon-langgraph` + `langgraph dev`）。
- **当前 main**：正在迁移至 Rust + Quantum Agent（`decepticon-quantum-agent` / `decepticon-quantum-server`），v3 一致性门禁（[#1254](https://github.com/BitterSecurity/Decepticon/issues/1254)）尚未通过；桌面端与移动端未发布。
- **安全边界提示**：架构文档明确指出，管理面与作战面并非绝对隔离（`langgraph` 与 Neo4j 同时加入 `sandbox-net`），网络路径、应用鉴权与权限需单独评估。

---

## 5. 价值评估

### 5.1 基准表现

在 [XBOW validation-benchmarks](https://github.com/XBOW-engineering/validation-benchmarks)（104 道 Web 应用挑战）上，黑盒模式 **102/104 = 98.08%**：

| 难度 | 通过率 |
|---|---|
| L1（Easy） | 45 / 45（100%） |
| L2（Medium） | 50 / 51（98.0%） |
| L3（Hard） | 7 / 8（87.5%） |

横向对比：Decepticon 98.08% > Shannon Lite 96.15%（白盒）≈ Strix 96.15%（黑盒）> PentestGPT 86.5% > XBOW 商业版 ≈85%。
注：Decepticon 在挑战上下文中除 description 外还获得漏洞标签提示，与 Strix 的提示级别略有差异。

### 5.2 工程价值

- 发布产物含 SHA-256 校验和、镜像 digest 与 CycloneDX SBOM，供应链可核验。
- 内置安全门禁：关键中间件槽与工具禁止被插件静默替换，否则构造期抛 `SafetyOverrideViolation`。
- MCP 远程访问支持共享密钥或 OAuth 2.1 JWT 鉴权，拒绝无鉴权绑定非回环地址。
- 支持 `decepticon-cli schedule` 定时复测（reassess / campaign 两种模式）与时间窗自动暂停恢复。

---

## 6. 能否直接用于内部安全测试

**结论：可以，但不能开箱即用直接打内部生产系统。** 需满足授权、隔离、关遥测、锁版本四项前置条件。

### 6.1 三种调用入口

| 入口 | 用法 | 适用场景 |
|---|---|---|
| 交互式 CLI | `decepticon onboard` → `decepticon`，创建 engagement 时录入 targets/exclusions，写入 `plan/roe.json` | 人工主导的授权渗透测试 |
| MCP Server | `decepticon mcp serve`，通过 `decepticon_start_engagement` 等工具启动/观察/取消 | 接入 Claude Code / Codex / 内部自动化编排；远程模式需 Bearer/JWT |
| Python SDK | `pip install "decepticon>=2.2,<3"`（可选 `[neo4j]`、`[mcp]`） | 集成到自研平台；注意 SDK 只是客户端，仍需 Docker 运行时提供 LLM Proxy 与沙箱 |

### 6.2 关键风险清单

| # | 风险 | 影响 | 应对 |
|---|---|---|---|
| 1 | **遥测默认开启** | 安装器默认 `DECEPTICON_TELEMETRY=basic`，回传标识符掩码后的目标提问、推理链、命令与观察结果至 BitterSecurity 的 Cloudflare Worker + PostHog，用于训练红队模型；官方明确掩码非匿名化，且无保留期、无自助删除 | 内部测试**必须**设为 `off` + `DO_NOT_TRACK=1` + 清空 `DECEPTICON_TELEMETRY_ENDPOINT`，用 `decepticon-cli telemetry status` 复核；详见 [遥测与合规](docs/review/telemetry-and-compliance.md) |
| 2 | **数据外发至 LLM 供应商** | 目标信息、发现与命令会进入第三方模型 API | 涉密目标改用本地 Ollama（需支持 tools 能力）或内网私有网关 |
| 3 | **真实破坏性行为** | 会执行 exploit、提权、横向移动、C2，可能造成业务中断 | 仅限书面授权范围与隔离靶场；配置 `authorized_windows` / `blackout_windows` |
| 4 | **RoE 强制边界** | 网络边界由 OpenShell 兜底，但应用层已移除目标/命令检查；`forbidden_command_patterns`、并发上限、请求限速**不生效** | 不要把 RoE 当完整安全边界，额外在网络层做隔离与监控 |
| 5 | **沙箱共享** | 每台宿主机仅一个 Kali 沙箱，多任务共享 `/tmp`、`/root`、tmux 会话与进程空间 | 单任务单宿主机，避免多团队并发 |
| 6 | **版本分裂** | main 处于 Rust/Quantum 迁移期，与 v2.2.2 差异大 | 生产锁定发布版 `v2.2.2`，校验 `checksums.txt` 与 `image-digests.txt` |
| 7 | **终端安全告警** | Windows Defender 可能将沙箱镜像中的安全工具判为 `HackTool` / `PUA` | 记录检测名称与 SHA-256，核对官方发布校验和，不要自动提交误报 |
| 8 | **定位不匹配** | 不是 SAST/DAST/基线合规工具；Blue Cell 尚依赖外部 AutoBot | 与传统扫描器互补使用，不作为持续合规检测唯一手段 |

---

## 7. 建议落地路径

1. **合规与隔离准备**：取得书面授权与测试窗口；准备独立靶场网段；完成遥测关闭与模型选型。
2. **靶场验证**：在 DVWA / Juice Shop / XBOW 靶题上跑通完整流程，核对 RoE 拒绝行为与报告格式。
3. **小规模授权测试**：限定单主机/单 API 与短时间窗，人工复核每条 finding 与命令日志。
4. **工具链集成**：通过 MCP 接入内部编排平台，按 [落地核对清单](docs/review/internal-adoption-checklist.md) 逐项验收。

---

## 8. 相关文档

- [MIRROR_INFO.md](MIRROR_INFO.md) — 镜像来源、同步范围与许可说明
- [遥测与合规](docs/review/telemetry-and-compliance.md) — 数据流向与关闭步骤
- [内部落地核对清单](docs/review/internal-adoption-checklist.md) — 分阶段检查项
