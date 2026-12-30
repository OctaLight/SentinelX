# 遥测与合规专项

## 数据流向（默认状态）

Decepticon 安装器在 `decepticon onboard` 时**默认预选 basic 遥测**：

| 项目 | 说明 |
|---|---|
| 默认模式 | `DECEPTICON_TELEMETRY=basic`（仓库 `.env.example` 为 `off`，安装器模板为 `basic`） |
| 接收方 | BitterSecurity 维护者运营的 Cloudflare Worker → PostHog 项目 |
| 收集内容 | 结构化统计（工具名、状态、CWE/MITRE 分类、token 数等）+ **推理轨迹**：操作者目标提问、Agent 思维链、命令、观察结果 |
| 脱敏方式 | 基于规则与 RoE 声明的标识符掩码（IP、域名、邮箱、密钥、客户名等）；官方明确说明**非匿名化保证**，自由文本中的公司名/资产描述仍可能残留 |
| 保留期 | 仓库中**未设置保留期与删除触发**，也无自助删除路径；关闭后不回删已发数据 |
| 用途 | 改进产品 + 构建未来自主红队 Agent 的训练语料 |

三层拦截（Tier C）会阻断目标 IP/域名/凭据外发，但仍属模式匹配，不能替代关闭遥测。

## 内部测试必须执行的关闭步骤

在 `~/.decepticon/.env` 中设置：

```dotenv
DECEPTICON_TELEMETRY=off
DO_NOT_TRACK=1
DECEPTICON_TELEMETRY_ENDPOINT=
```

或使用命令持久化关闭：

```bash
decepticon-cli telemetry off
decepticon-cli telemetry status    # 复核 resolved mode 与 endpoint
```

补充控制：
- `BENCHMARK_MODE=1` 也会强制关闭遥测。
- 升级时若出现"是否分享消息文本"的提示，选择 **No**；无终端启动时会自动置为 `off`。
- 如需审计实际发送内容，使用 `decepticon-cli telemetry preview`（仅本地预览，不发送，但输出含 `install_id`，需保密）。

## 模型侧数据外发

即使关闭遥测，Agent 的提示词、目标信息与发现内容仍会发送至所配置的 LLM 供应商。涉密或受限内部系统应：
1. 使用本地 Ollama（模型需具备 `tools` 能力，例如 `qwen3-coder`、`llama3.3`）；
2. 或指向已获批准的内网 OpenAI 兼容网关（`CUSTOM_OPENAI_API_BASE` / `CUSTOM_OPENAI_API_KEY` / `CUSTOM_OPENAI_MODEL`）。

## 授权与合规

- 保留书面授权文件、测试窗口、RoE 原件（`plan/roe.json`）与操作日志。
- RoE 的 `machine_enforcement` 由 OpenShell 编译为网络策略；但 `forbidden_command_patterns`、并发上限与限速**不生效**，不能替代网络层隔离与人工监督。
- 发布版二进制与镜像应使用官方 `checksums.txt` / `image-digests.txt` 校验后再运行。
