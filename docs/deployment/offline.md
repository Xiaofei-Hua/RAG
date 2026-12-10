# Offline and Air-gapped Deployment

离线包不是跨平台 wheelhouse：它绑定在线机的 OS ID/版本、CPU 架构、Python 精确版本与 ABI。
目标机必须预装匹配的 Python、系统共享库、GPU 驱动和 Ollama 可执行文件；脚本不会在气隙机安装
系统组件。

## 1. Build on a Matching Connected Host

先完成普通本地部署和模型预热，再生成包：

```bash
./deploy.sh --build-offline-bundle
```

需要 OCR 或 Office 解析时，构建和安装必须使用同一 extra：

```bash
./deploy.sh --with-ocr --with-doc --build-offline-bundle \
  --offline-bundle-dir /srv/releases/rag-offline-20260802
```

`--with-ocr` 还要求在线机已通过一份受控扫描件预热
`~/.paddlex/official_models`；缓存缺失时 bundle 构建会失败，避免产出首用仍需联网的伪气隙包。

构建器要求 tracked 文件相对 `HEAD` 无 staged/unstaged 改动，以 `git ls-files --cached` 审核路径，
再用 `git archive HEAD` 复制发布输入；未跟踪文件不会进入制品。随后另行加入 `web/dist`、项目本地模型、固定 uv 和专用
uv cache；`.env` 与 `deploy/secrets/` 被排除。包内
`SHA256SUMS` 覆盖全部文件，`bundle-metadata.env` 记录源 commit、平台与 extra；选择 OCR 时同时包含
PaddleOCR official model cache。`local-models` cache 包含 `uv.lock` 锁定的 FlagEmbedding 及闭包；
构建器在删除隔离 cache venv 和生成 hash 前，以 `--offline --no-sync` 导入 class 并校验 adapter 签名，
因此不会用主项目 venv 的健康状态掩盖 bundle 缺包。

## 2. Transfer and Install

通过组织批准的介质传输 tarball，并在目标机再次校验外层制品 hash。解压后，以部署账户运行：

```bash
sudo install -d -m 0755 -o "$USER" -g "$USER" /opt/rag-platform
tar -xzf rag-offline-20260802.tar.gz
cd rag-offline-20260802
./install_offline.sh /opt/rag-platform
```

安装器先校验内部 SHA-256 和平台/ABI，再执行 bundled uv 的
`uv sync --frozen --offline`，并用目标 `.venv` 执行同一 FlagEmbedding runtime smoke；该阶段只读
bundle cache，不会联网。hash/平台不匹配会在写目标前失败，依赖 sync/smoke 失败则不宣告安装成功。
首次安装只从非 secret 示例创建
`.env`，必须离线编辑真实生产 secret、origin、profile 和模型路径后才能启动。目标必须是明确的
应用子目录；`/`、顶层系统目录、用户 home、bundle 自身和符号链接都会被拒绝。

## 3. Upgrade and Rollback

升级前停止服务并确认备份空间：

```bash
sudo systemctl stop rag-platform
./install_offline.sh /opt/rag-platform --upgrade
```

`--upgrade` 会在任何目标 mutation 前于目标父目录生成带时间戳的完整 tar 备份，并先用 `tar -tzf`
校验，再保留现有 `.env` 与数据继续安装。该 installer 是“已校验备份 + 人工恢复”，不是原子目录切换；
FlagEmbedding smoke 失败时目标可能已部分更新，但不会输出成功。保持服务停止，核对终端打印的准确
backup 路径，把部分目标移到一个新的 failed 目录留证，然后从目标父目录解压该 archive：

```bash
RAG_FAILED_TARGET=/opt/rag-platform.failed.$(date +%Y%m%d%H%M%S)
RAG_BACKUP_ARCHIVE=/opt/rag-platform.backup.YYYYMMDDHHMMSS.tar.gz
mv /opt/rag-platform "$RAG_FAILED_TARGET"
tar -C /opt -xzf "$RAG_BACKUP_ARCHIVE"
```

不要覆盖式解压，也不要猜测 backup 名称。恢复后重新应用 [Bare Metal](bare-metal.md) 的所有权边界，
验证 `/live`、`/health` 和一条真实检索。首次安装 smoke 失败时没有旧 target backup；保留失败目录用于
诊断，在匹配在线机重建完整 bundle 后重新安装。

不要复用不同发行版、架构或 Python patch/ABI 构建的离线包，也不要用 `--upgrade` 绕过平台校验。

## Local RAG Scheduling and Publication

本地9B/general运行时的调度、中文流程分类、忙碌/未完成终态与回滚见[Bounded Local RAG](BOUNDED_LOCAL_RAG.md)。16GB机器使用单应用worker、Ollama parallel=1、context4096；调度默认fair，中文流程优化默认true，英文/比较/改写/非流程保持原完整生成。流程在全文检查后发布，最终生成仍一次；已有显式false继续生效。配置修改后重启，真实质量/耗时及样本限制见[实验结果](../specs/procedure-relevance-order/results.md)。
