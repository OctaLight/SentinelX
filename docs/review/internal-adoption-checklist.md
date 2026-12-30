# 内部安全测试落地核对清单

## 阶段 0：合规与环境准备

| # | 检查项 | 状态 | 备注 |
|---|---|---|---|
| 0.1 | 已取得系统所有者书面授权与测试时间窗 | [ ] | 明确 in-scope / out-of-scope 资产与禁止操作 |
| 0.2 | 已准备隔离测试网段或靶场，不与生产共享宿主机 | [ ] | 沙箱为每宿主机单实例，共享 `/tmp` 与 tmux |
| 0.3 | 已关闭遥测并复核 `decepticon-cli telemetry status` | [ ] | `DECEPTICON_TELEMETRY=off` + `DO_NOT_TRACK=1` + 空 endpoint |
| 0.4 | 已确定模型供应商；涉密目标改用本地 Ollama / 内网网关 | [ ] | 本地模型需具备 tools 调用能力 |
| 0.5 | 已锁定发布版 `v2.2.2` 并校验 checksums / image-digests | [ ] | 不使用 main 源码直接跑生产 |
| 0.6 | Docker + Compose v2 就绪，资源满足 8/16 GB 内存、20 GB 磁盘 | [ ] | Windows 建议 WSL2 + Docker Desktop |

## 阶段 1：靶场验证

| # | 检查项 | 状态 | 备注 |
|---|---|---|---|
| 1.1 | `decepticon onboard` 完成，核心服务健康检查通过 | [ ] | PostgreSQL / LiteLLM / Neo4j / Sandbox / LangGraph |
| 1.2 | 创建测试 engagement，确认 `plan/roe.json` 范围与授权一致 | [ ] | 核对归一化后的 targets 与 exclusions |
| 1.3 | 在 DVWA / Juice Shop / XBOW 靶题跑通一次完整测试 | [ ] | 验证侦察 → 利用 → 报告链路 |
| 1.4 | 故意配置超范围目标，确认 RoE 拒绝生效 | [ ] | 缺失或空 `machine_enforcement` 应 fail-closed |
| 1.5 | 验证时间窗外运行会暂停，且窗口内可恢复 | [ ] | `authorized_windows` / `blackout_windows` |

## 阶段 2：受控内部测试

| # | 检查项 | 状态 | 备注 |
|---|---|---|---|
| 2.1 | 单次仅运行一个 engagement，避免沙箱状态交叉 | [ ] | 每任务后清理容器或隔离宿主机 |
| 2.2 | 限制在授权时间窗内执行，保留人工监督与中止通道 | [ ] | `Esc` 暂停，`/resume` 恢复 |
| 2.3 | 每条 finding 由人工复核，区分真阳性/误报/业务影响 | [ ] | 输出位于 `findings/` 与 `report/` |
| 2.4 | 保存操作日志、命令轨迹与 RoE 变更审计记录 | [ ] | 用于复盘与合规举证 |
| 2.5 | 测试结束后清理 C2 工件、临时文件与凭据 | [ ] | 参考 `cleanup.json` 规划文档 |

## 阶段 3：工具链集成（可选）

| # | 检查项 | 状态 | 备注 |
|---|---|---|---|
| 3.1 | 通过 `decepticon mcp serve` 接入编排平台 | [ ] | 远程模式必须配置 Bearer 或 JWT 鉴权 |
| 3.2 | 自动化调用时通过 `instruction` 显式传入 in/out of scope | [ ] | MCP 不替代操作者授权责任 |
| 3.3 | 与传统 SAST / DAST / 基线扫描形成互补，而非替代 | [ ] | 明确各自覆盖范围与复测频率 |
