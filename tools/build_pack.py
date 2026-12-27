# -*- coding: utf-8 -*-
"""从 seeds/risk_words.tsv 生成违规词扩展包与清单（仅用标准库，Python 3.8+）。

用法：
    python tools/build_pack.py                 # 生成 packs/risk-pack.json + packs/manifest.json
    python tools/build_pack.py --version 2027-01-05
    python tools/build_pack.py --check         # 只校验，不写文件

词表格式（seeds/*.tsv）：
    类别<TAB>词         # 以 # 开头的行是注释，空行忽略；也兼容 "类别|词" 或 "类别,词"

规则（全部是固定规则，不调用任何模型）：
  · 类别只能是 8 类之一；
  · 词长 2–12 个字、不含空白；
  · 同一个词重复出现只保留一次（先出现的类别优先）；
  · 内容没变时不重写文件（幂等），方便定时任务/提交钩子直接调用。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED_DIR = os.path.join(ROOT, "seeds")
PACK_DIR = os.path.join(ROOT, "packs")
PACK_PATH = os.path.join(PACK_DIR, "risk-pack.json")
MANIFEST_PATH = os.path.join(PACK_DIR, "manifest.json")
SCHEMA = 1
PACK_ID = "risk"
CATS = ["绝对化用语", "医疗功效", "虚假承诺", "时限稀缺",
        "价格促销", "资质背书", "诱导导流", "平台敏感"]
TZ = timezone(timedelta(hours=8))


def now_iso() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def load_seeds() -> tuple[OrderedDict, list[str]]:
    """读取 seeds/*.tsv，返回 ({类别: [词]}, [问题说明])。"""
    words: dict[str, list[str]] = {c: [] for c in CATS}
    seen: dict[str, str] = {}
    problems: list[str] = []
    for fn in sorted(os.listdir(SEED_DIR)):
        if not fn.lower().endswith((".tsv", ".txt")):
            continue
        path = os.path.join(SEED_DIR, fn)
        with open(path, "r", encoding="utf-8-sig") as f:
            for ln, raw in enumerate(f, 1):
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if "\t" in line:
                    parts = line.split("\t")
                elif "|" in line:
                    parts = line.split("|")
                else:
                    parts = line.split(",", 1)
                if len(parts) < 2:
                    problems.append(f"{fn}:{ln} 缺少分隔符：{line[:30]}")
                    continue
                cat, word = parts[0].strip(), parts[1].strip()
                if cat not in CATS:
                    problems.append(f"{fn}:{ln} 未知类别「{cat}」")
                    continue
                if not (2 <= len(word) <= 12) or any(ch.isspace() for ch in word):
                    problems.append(f"{fn}:{ln} 词长/空白不合规：{word!r}")
                    continue
                if word in seen:
                    if seen[word] != cat:
                        problems.append(f"{fn}:{ln} 「{word}」已在「{seen[word]}」，忽略")
                    continue
                seen[word] = cat
                words[cat].append(word)
    out: OrderedDict = OrderedDict()
    for c in CATS:
        if words[c]:
            out[c] = words[c]
    return out, problems


def existing_words() -> dict | None:
    try:
        with open(PACK_PATH, "r", encoding="utf-8-sig") as f:
            obj = json.load(f)
        w = obj.get("words")
        return w if isinstance(w, dict) else None
    except Exception:
        return None


def build(version: str) -> tuple[dict, dict, bytes]:
    words, problems = load_seeds()
    if problems:
        for p in problems:
            print("[!]", p)
    total = sum(len(v) for v in words.values())
    if total < 10:
        raise SystemExit(f"[x] 词表过少（{total} 词），拒绝生成")
    if total > 3000:
        raise SystemExit(f"[x] 词表过大（{total} 词），拒绝生成")
    notes = f"词库扩展包 {version} · 共 {total} 词 · 由 seeds/risk_words.tsv 自动生成"
    pack = {
        "schema": SCHEMA,
        "id": PACK_ID,
        "version": version,
        "generated": now_iso(),
        "notes": notes,
        "words": words,
    }
    raw = (json.dumps(pack, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    sha = hashlib.sha256(raw).hexdigest()
    manifest = {
        "schema": SCHEMA,
        "generated": now_iso(),
        "packs": {
            PACK_ID: {
                "version": version,
                "url": "packs/risk-pack.json",
                "sha256": sha,
                "size": len(raw),
                "words": total,
                "notes": notes,
            }
        },
    }
    return pack, manifest, raw


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="生成违规词扩展包与清单")
    ap.add_argument("--version", default=os.environ.get("PACK_VERSION", "").strip())
    ap.add_argument("--check", action="store_true", help="只校验与比对，不写文件")
    args = ap.parse_args(argv)

    version = args.version or datetime.now(TZ).strftime("%Y-%m-%d")
    pack, manifest, raw = build(version)

    # 内容没变（忽略 generated/version/notes）→ 幂等跳过
    cur = existing_words()
    if cur is not None and cur == json.loads(json.dumps(pack["words"])):
        print("[=] 词表内容未变化，保持现有包不变")
        return 0
    print(f"[+] 词表：{sum(len(v) for v in pack['words'].values())} 词 / {len(pack['words'])} 类")
    if args.check:
        print("[=] --check 模式，不写文件")
        return 0

    os.makedirs(PACK_DIR, exist_ok=True)
    with open(PACK_PATH, "wb") as f:
        f.write(raw)
    with open(MANIFEST_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    info = manifest["packs"][PACK_ID]
    print(f"[+] {os.path.relpath(PACK_PATH, ROOT)}  sha256={info['sha256'][:16]}…  {info['size']} bytes")
    print(f"[+] {os.path.relpath(MANIFEST_PATH, ROOT)}  version={version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
