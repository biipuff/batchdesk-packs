# batchdesk-packs

「批量出片台」的**违规词扩展词库**托管仓库（公开只读）。客户端（v1.2.0+）会在启动时静默检查、也可在「违规词预检」页点「更新词库」手动刷新。

- 只托管很小的 JSON 文本，**不接收、不存储任何用户素材、文案或账号数据**；
- 客户端只发 GET 请求，断网/超时/校验失败自动回退到内置词库，不影响出片与检测；
- 词库仅作发布前辅助自查参考，**不构成法律意见，也不承诺平台过审**。

## 目录

```
packs/risk-pack.json      词库扩展包（下载这个）
packs/manifest.json       清单：版本号、sha256、大小
seeds/risk_words.tsv      词表源文件（类别<TAB>词），改它即可
tools/build_pack.py       从词表生成词包与清单（仅标准库）
.github/workflows/        push 后自动重建并提交 packs/
```

## 怎么更新词库（全自动，无需人工发版）

1. 在 GitHub 网页打开 `seeds/risk_words.tsv` → 点铅笔编辑；
2. 在对应分类下加词（每行 `类别	词`，2–12 个字），提交 Commit；
3. GitHub Actions 自动运行 `python tools/build_pack.py`，重建 `packs/risk-pack.json` 与 `manifest.json` 并提交；
4. 客户端下次检查（每天最多一次，或手动点「更新词库」）即可拿到新词库。

本地也可以手动重建：

```bash
python tools/build_pack.py              # 版本号默认取当天日期
python tools/build_pack.py --version 2027-01-05
```

内容没变时脚本不会改动文件（幂等）。

## 客户端读取地址

- `https://cdn.jsdelivr.net/gh/biipuff/batchdesk-packs@main/packs/manifest.json`（默认首选）
- `https://biipuff.github.io/batchdesk-packs/packs/manifest.json`（需在 Settings → Pages 开启 main 分支）
- `https://raw.githubusercontent.com/biipuff/batchdesk-packs/main/packs/manifest.json`（备用）

## 许可

- `tools/`、`packs/`、`seeds/` 为本项目自编内容，可随客户端自由使用、复制与修改；
- 词表由运营者整理维护，仅供参考。
