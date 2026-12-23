#!/usr/bin/env python3
"""Scan ProjectXYY Antigravity conversations and export compact digests for department memory sync.

Usage:
  python3 ~/.gemini/config/plugins/projectxyy-combat/scripts/scan_convs.py [--since YYYY-MM-DD] [--out-dir DIR] [--json]
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import urllib.request

BRAIN_ROOT = os.path.expanduser("~/.gemini/antigravity/brain")
SUMMARY_DB = os.path.expanduser("~/.gemini/antigravity/conversation_summaries.db")


def default_workspace_match() -> str:
    base = os.path.basename(os.getcwd().rstrip("/\\"))
    return base if base else "ProjectXYY"


def fetch_conversations(project_id: str, workspace_match: str):
    """Prefer live ConversationService API; fall back to local SQLite summary DB."""
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS")
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN")
    if addr and csrf and project_id:
        try:
            req = urllib.request.Request(
                f"http://{addr}/product.v1.ConversationService/ListConversations",
                data=json.dumps({
                    "projectId": project_id,
                    "pageSize": 100,
                    "includeArchived": False,
                }).encode(),
                headers={
                    "Content-Type": "application/json",
                    "Connect-Protocol-Version": "1",
                    "x-antigravity-csrf-token": csrf,
                },
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                items = json.loads(resp.read().decode()).get("conversations", [])
            return [
                {
                    "id": c["id"],
                    "title": c.get("annotations", {}).get("title") or c.get("state", {}).get("summary", ""),
                    "pinned": bool(c.get("annotations", {}).get("pinned", False)),
                    "updated": c.get("state", {}).get("updateTime", "")[:16],
                }
                for c in items
            ]
        except Exception as exc:
            print(f"[warn] ConversationService unavailable ({exc}), falling back to SQLite", file=sys.stderr)

    if not os.path.isfile(SUMMARY_DB):
        return []
    conn = sqlite3.connect(f"file:{SUMMARY_DB}?mode=ro", uri=True)
    if project_id:
        rows = conn.execute(
            """
            SELECT conversation_id, title, last_modified_time
            FROM conversation_summaries
            WHERE (project_id = ? OR workspace_uris LIKE ?)
              AND parent_conversation_id = ''
            ORDER BY last_modified_time DESC
            LIMIT 100
            """,
            (project_id, f"%{workspace_match}%"),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT conversation_id, title, last_modified_time
            FROM conversation_summaries
            WHERE workspace_uris LIKE ?
              AND parent_conversation_id = ''
            ORDER BY last_modified_time DESC
            LIMIT 100
            """,
            (f"%{workspace_match}%",),
        ).fetchall()
    conn.close()
    return [{"id": r[0], "title": r[1] or "", "pinned": False, "updated": str(r[2])[:16]} for r in rows]


def clean_text(raw: str) -> str:
    s = re.sub(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", "", raw, flags=re.S)
    s = re.sub(r"<USER_REQUEST>(.*?)</USER_REQUEST>", r"\1", s, flags=re.S)
    s = re.sub(r"<USER_SETTINGS_CHANGE>.*?</USER_SETTINGS_CHANGE>", "", s, flags=re.S)
    return re.sub(r"\s+", " ", s).strip()


def extract_digest(conv_id: str, max_turns: int = 12):
    bdir = os.path.join(BRAIN_ROOT, conv_id)
    tpath = os.path.join(bdir, ".system_generated", "logs", "transcript.jsonl")
    artifacts = []
    if os.path.isdir(bdir):
        for fn in sorted(os.listdir(bdir)):
            if fn.endswith((".md", ".html")) and not fn.startswith("."):
                summ = ""
                mp = os.path.join(bdir, fn + ".metadata.json")
                if os.path.isfile(mp):
                    try:
                        m = json.load(open(mp, encoding="utf-8"))
                        summ = " ".join(str(m.get("summary") or m.get("Summary") or "").split())[:220]
                    except Exception:
                        pass
                artifacts.append({"file": fn, "summary": summ})

    turns = []
    if os.path.isfile(tpath):
        cur_u = None
        last_a = ""
        with open(tpath, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                tp = o.get("type")
                if tp == "USER_INPUT" and o.get("source") == "USER_EXPLICIT":
                    if cur_u is not None:
                        turns.append({"date": cur_u[0], "user": cur_u[1][:260], "assistant": last_a[:360]})
                    cur_u = (o.get("created_at", "")[:10], clean_text(str(o.get("content", ""))))
                    last_a = ""
                elif tp == "PLANNER_RESPONSE" and o.get("source") == "MODEL":
                    c = clean_text(str(o.get("content", "")))
                    if c:
                        last_a = c
        if cur_u is not None:
            turns.append({"date": cur_u[0], "user": cur_u[1][:260], "assistant": last_a[:360]})

    total_turns = len(turns)
    if total_turns > max_turns:
        head = turns[:4]
        tail = turns[-(max_turns - 4):]
        turns = head + tail
    return total_turns, artifacts, turns


def main():
    ap = argparse.ArgumentParser(description="Scan ProjectXYY Antigravity conversations for memory sync.")
    ap.add_argument("--project-id", default=os.environ.get("ANTIGRAVITY_PROJECT_ID", ""))
    ap.add_argument("--workspace-match", default=default_workspace_match(), help="Substring of workspace URI to match (defaults to current directory name)")
    ap.add_argument("--since", default="", help="Only include conversations updated on/after YYYY-MM-DD")
    ap.add_argument("--max-turns", type=int, default=12, help="Sampled turns per conversation (use 20-30 for initial bootstrap)")
    ap.add_argument("--out-dir", default="", help="Optional directory to write markdown digest")
    ap.add_argument("--json", action="store_true", help="Print JSON output")
    args = ap.parse_args()

    cur_conv = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "")
    convs = fetch_conversations(args.project_id, args.workspace_match)
    results = []
    for c in convs:
        if c["id"] == cur_conv:
            continue
        if args.since and c["updated"][:10] < args.since:
            continue
        n_turns, arts, turns = extract_digest(c["id"], max_turns=args.max_turns)
        results.append({
            "id": c["id"],
            "short": c["id"][:8],
            "title": c["title"],
            "pinned": c["pinned"],
            "updated": c["updated"],
            "turns": n_turns,
            "artifacts": arts,
            "sample_turns": turns,
        })

    if args.out_dir:
        os.makedirs(args.out_dir, exist_ok=True)
        md_lines = [f"# ProjectXYY 对话增量扫描（since={args.since or 'ALL'}，共 {len(results)} 条）\n"]
        for r in results:
            pin = "★" if r["pinned"] else ""
            md_lines.append(f"\n## {pin}[{r['short']}] {r['title']} ({r['updated']}, {r['turns']} 轮)")
            for a in r["artifacts"][:8]:
                md_lines.append(f"- 产物 `{a['file']}`: {a['summary']}")
            for t in r["sample_turns"]:
                md_lines.append(f"- [{t['date']}] **Ryan**: {t['user']}")
                if t["assistant"]:
                    md_lines.append(f"  - 结论: {t['assistant']}")
        out_path = os.path.join(args.out_dir, "unitymac_conv_digest.md")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))
        print(f"Wrote digest ({len(results)} convs) -> {out_path}")

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print(f"Found {len(results)} conversations (since={args.since or 'ALL'}):")
        for r in results[:30]:
            pin = "★" if r["pinned"] else " "
            print(f"  {pin} {r['short']} | {r['updated']} | T={r['turns']:3d} | A={len(r['artifacts']):2d} | {r['title']}")
        if len(results) > 30:
            print(f"  ... ({len(results) - 30} more)")


if __name__ == "__main__":
    main()
