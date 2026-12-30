# 镜像说明

| 项目 | 内容 |
|---|---|
| 镜像仓库 | `OctaLight/SentinelX`（Public） |
| 上游仓库 | [BitterSecurity/Decepticon](https://github.com/BitterSecurity/Decepticon) |
| 许可证 | Apache-2.0（保留上游 `LICENSE` 与 `THIRD_PARTY_LICENSES.md`） |
| 同步范围 | 全部 `refs/heads/*`（207 个分支）与 `refs/tags/*`（101 个标签），含完整提交历史 |
| 不包含 | `refs/pull/*`（GitHub 不允许通过 push 写入隐藏引用） |
| 附加内容 | 规范化中文 `README.md`、`REVIEW_ZH.md`、`MIRROR_INFO.md`、`docs/review/*` — 梳理与评估文档 |
| 上游内容 | 源码与 `docs/` 原文未作任何修改；原始 `README.md` 完整保留为 `README_UPSTREAM.md` |
| 首次同步 | 2026-12-30（上游 `main` 提交 `0fc3de26` 之后，最新发布 `v2.2.2`） |

## 同步方式

```bash
git clone --mirror https://github.com/BitterSecurity/Decepticon.git
git -C Decepticon.git push https://github.com/OctaLight/SentinelX.git \
  'refs/heads/*:refs/heads/*' 'refs/tags/*:refs/tags/*'
```

后续增量同步可重复上述 push 命令；请勿使用 `push --mirror`（会因 `refs/pull/*` 被远端拒绝而报错）。

## 启动检查与增量同步

本地启动时可通过 `scripts/start.sh`（Windows：`scripts/start.cmd`）自动检查上游 `main` 分支与新标签，并在发现更新时询问是否合并上游能力；同步过程会保留本地中文文档与启动工具，并将上游最新 README 写入 `README_UPSTREAM.md`。仅执行检查可使用 `python scripts/sentinelx_startup.py --check`，确认同步使用 `--sync -y`。检查结果缓存在 `.git/sentinelx-upstream.json`，默认每 24 小时检查一次；仓库还配置了每日定时检查工作流 `.github/workflows/sentinelx-upstream-check.yml`。

## 免责声明

本镜像仅供技术调研、授权安全测试与学习使用。任何对计算机系统的未授权访问均属违法，使用者需自行取得系统所有者明确书面授权并承担相应责任。
