#!/usr/bin/env python3
"""
push_grammar_today.py — 每天推 1 条语法点（与单词卡双线并行）。

策略（与 push_today.py 一致，台账独立）：
1. 读 cards/grammar/.push-log.jsonl。
2. 已推的最大 G 编号 N → 今天推 G(N+1)。
3. 今天已有 state=ok 的记录 → 跳过，防重复。
4. 发送超时（UncertainError，退出码 2）→ 记 uncertain，不自动重发，人工核对后 --force。

图片/跟读页：
- https://cdn.jsdelivr.net/gh/<repo>@main/site/gNN.png
- https://<owner>.github.io/<repo>/site/gNN.html
"""
import datetime
import glob
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import push_dingtalk as pd  # noqa: E402

CARDS = ROOT / "cards" / "grammar"
LOG = CARDS / ".push-log.jsonl"


def read_log():
    return pd.read_log(LOG)


def today_cn():
    d = os.environ.get("TZ_DATE", "")
    if d:
        return d
    return datetime.datetime.utcnow().astimezone(
        datetime.timezone(datetime.timedelta(hours=8))).date().isoformat()


def clean(s):
    import re
    s = re.sub(r"</?(em|b|strong)>", "**", str(s))
    s = re.sub(r"<br\s*/?>", "\n", s)
    return s.replace("****", "")


def build_md(c, img_url, page_url):
    """语法卡专用群内 markdown。"""
    lines = []
    lines.append(f"### 每日语法点 G{c['g']:02d} · {c['title']}")
    if c.get("theme"):
        lines.append(f"> {c['theme']}")
    lines.append("")
    if img_url:
        lines.append(f"![语法点记录贴]({img_url})")
        lines.append("")
    if page_url:
        lines.append(f"[点这里打开跟读版（可点读发音）]({page_url})")
        lines.append("")
    lines.append(f"**今日语法**：{clean(c['formula']['big'])}")
    if c.get("formula", {}).get("say"):
        lines.append(f"`{c['formula']['say']}`")
    lines.append("")
    if c.get("lead"):
        lines.append(clean(c["lead"]))
        lines.append("")
    if c.get("compare"):
        lines.append("**易错提醒**")
        for x in c["compare"]:
            lines.append(f"- ~~{x['bad']}~~ → **{x['good']}**　{x['why']}")
        lines.append("")
    if c.get("examples"):
        lines.append("**跟读例句**")
        for e in c["examples"]:
            lines.append(f"- {e['en']}　{e['zh']}")
        lines.append("")
    if c.get("rule"):
        lines.append(f"**一句话记牢**：{clean(c['rule']['formula'])}")
        lines.append(clean(c["rule"]["tip"]))
        lines.append("")
    lines.append("---")
    lines.append("**今天怎么做**：看表格读 2 遍 → 读例句 → 在留白处自己造 2 句")
    if c.get("nextG"):
        lines.append(f"\n明日语法点：**{c['nextG']}**")
    return "\n".join(lines)


def main():
    today = today_cn()
    log = read_log()
    ok = [r for r in log if r.get("state", "ok") == "ok" or "state" not in r]
    gs = sorted({int(r["g"]) for r in ok if r.get("g")})
    today_ok = [int(r["g"]) for r in ok if r.get("date") == today and r.get("g")]

    if today_ok:
        print(f"[跳过] 北京时间 {today} 已推语法 G{min(today_ok):02d}，不重复。")
        return 0

    next_g = (gs[-1] + 1) if gs else 1
    print(f"[进度] 语法已推至 G{gs[-1]:02d}，今天推 G{next_g:02d}（{today}）。" if gs
          else f"[进度] 语法今天推 G{next_g:02d}（{today}）。")

    f = CARDS / f"g{next_g:02d}.json"
    if not f.exists():
        print(f"[缺卡] 没有 G{next_g:02d} 的语法卡 JSON。")
        return 1
    c = json.loads(f.read_text(encoding="utf-8"))

    repo = os.environ.get("GITHUB_REPOSITORY", "owner/repo")
    owner, _, name = repo.partition("/")
    img_url = f"https://cdn.jsdelivr.net/gh/{repo}@main/site/g{next_g:02d}.png"
    page_url = f"https://{owner}.github.io/{name}/site/g{next_g:02d}.html"

    webhook, secret = pd.load_conf()
    url = pd.signed_url(webhook, secret)
    title = f"每日语法点 G{next_g:02d} · {c['title']}"
    md = build_md(c, img_url, page_url)

    try:
        pd.send_markdown(url, title, md, [])
    except pd.UncertainError as e:
        pd.append_log(LOG, {
            "ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "date": today, "g": next_g, "title": title,
            "img_url": img_url, "page_url": page_url, "state": "uncertain",
        })
        print(f"[可能已送达] 无回执（{e}），不自动重发。台账记 uncertain，请到群里核对。", file=sys.stderr)
        return 2

    pd.append_log(LOG, {
        "ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "date": today, "g": next_g, "title": title,
        "img_url": img_url, "page_url": page_url, "state": "ok",
    })
    print(f"[完成] 语法 G{next_g:02d} · {c['title']} 已推送并入台账。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
