#!/usr/bin/env python3
"""清理 Release 与 tag，只保留指定版本。

用法（在仓库根目录执行）：
  GITEE_TOKEN=xxx python3 release/cleanup_old.py --platform gitee --keep v0.6.4
  GH_TOKEN=xxx     python3 release/cleanup_old.py --platform github --keep v0.6.4

  # 只看会删什么，不真删（GitHub dry-run 可匿名跑）
  python3 release/cleanup_old.py --platform github --keep v0.6.4 --dry-run

安全规则：
  - 只删「能解析成 v数字.数字.数字 且严格小于 --keep」的版本。
  - 当前版本、比当前更新的版本、非版本格式的 tag 一律保留。
  - 逐个删除，间隔 1 秒，避免 Gitee 限流 403。
"""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

CONFIG = {
    "gitee": {
        "api": "https://gitee.com/api/v5/repos/lzp-zl/meiying-tv",
        "token_env": "GITEE_TOKEN",
    },
    "github": {
        "api": "https://api.github.com/repos/lzp1314/meiying-tv",
        "token_env": "GH_TOKEN",
    },
}


def version_key(tag):
    """v0.4.10 -> (0,4,10)；格式不符返回 None（这类 tag 永不删）。"""
    s = tag[1:] if tag.startswith("v") else tag
    parts = s.split(".")
    if not parts or any(not p.isdigit() for p in parts):
        return None
    return tuple(int(p) for p in parts)


def is_older(tag, keep):
    a, b = version_key(tag), version_key(keep)
    return a is not None and b is not None and a < b


def request(method, url, platform, token, body=None):
    if platform == "gitee":
        sep = "&" if "?" in url else "?"
        url = url + sep + "access_token=" + token
    headers = {"User-Agent": "meiying-tv-cleanup/1.0"}
    if platform == "github" and token:
        headers["Authorization"] = "Bearer " + token
        headers["Accept"] = "application/vnd.github+json"
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode("utf-8")
            return r.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as e:
        if e.code in (200, 204):
            return e.code, None
        raw = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {e.code} {method}: {raw[:200]}")


def list_all(cfg, platform, token, suffix):
    out, page = [], 1
    while True:
        url = cfg["api"] + "/" + suffix + "?per_page=100&page=" + str(page)
        _, data = request("GET", url, platform, token)
        if not data:
            break
        out.extend(data)
        if len(data) < 100:
            break
        page += 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform", choices=("gitee", "github"), required=True)
    ap.add_argument("--keep", required=True, help="要保留的版本 tag，例如 v0.6.4")
    ap.add_argument("--token", help="令牌；不传则从对应环境变量读")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不执行删除")
    ap.add_argument("--no-tag", action="store_true", help="只删 Release，不删 tag")
    args = ap.parse_args()

    cfg = CONFIG[args.platform]
    token = args.token or os.environ.get(cfg["token_env"], "")
    if not token and not (args.dry_run and args.platform == "github"):
        raise SystemExit("缺少令牌：设置 " + cfg["token_env"] + " 或传 --token")

    keep = args.keep
    if version_key(keep) is None:
        raise SystemExit("保留版本号格式不对：" + keep)

    releases = list_all(cfg, args.platform, token, "releases")
    tags = list_all(cfg, args.platform, token, "tags")

    old_releases = [r for r in releases if is_older(r.get("tag_name", ""), keep)]
    old_tags = [t.get("name", "") for t in tags if is_older(t.get("name", ""), keep)]

    print("平台 %s：保留 %s" % (args.platform, keep))
    print("Release 共 %d 个，待删 %d：%s"
          % (len(releases), len(old_releases), ", ".join(r["tag_name"] for r in old_releases)))
    print("Tag 共 %d 个，待删 %d：%s"
          % (len(tags), len(old_tags), ", ".join(old_tags)))

    if args.dry_run:
        print("[dry-run] 未执行删除")
        return

    for r in old_releases:
        request("DELETE", cfg["api"] + "/releases/" + str(r["id"]), args.platform, token)
        print("  删除 Release " + r["tag_name"])
        time.sleep(1)

    if not args.no_tag:
        for tag in old_tags:
            if args.platform == "gitee":
                cp = subprocess.run(["git", "push", "origin", "--delete", tag],
                                    capture_output=True, text=True)
                ok = cp.returncode == 0
                if not ok:
                    print("    " + (cp.stderr or "").strip()[:200])
            else:
                try:
                    request("DELETE", cfg["api"] + "/git/refs/tags/" + tag,
                            args.platform, token)
                    ok = True
                except RuntimeError as e:
                    ok = False
                    print("    " + str(e)[:200])
            print(("  删除 Tag " if ok else "  跳过 Tag（可能已不存在）") + tag)
            time.sleep(1)

    print("清理完成")


if __name__ == "__main__":
    main()
