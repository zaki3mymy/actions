"""PR を自動でマージしてよいかを判定し、結果を PR のコメントに載せる。マージはしない。

コメントせずに結果だけを見るには、--dry-run を付ける。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from dataclasses import dataclass
from typing import Any

MARKER = "<!-- auto-merge-check -->"
BOT = "github-actions[bot]"
MAX_LISTED_FILES = 5
MINIMIZE = """
mutation($id: ID!) {
  minimizeComment(input: { subjectId: $id, classifier: OUTDATED }) {
    minimizedComment { isMinimized }
  }
}
"""


@dataclass(frozen=True)
class Condition:
    ok: bool
    text: str


def judge(
    pull: dict[str, Any],
    allowed_paths: list[str],
    files: list[str],
    reviews: list[dict[str, Any]],
) -> list[Condition]:
    return [
        _judge_pull(pull),
        _judge_files(allowed_paths, files),
        _judge_review(pull["head"]["sha"], reviews),
    ]


def is_auto(conditions: list[Condition]) -> bool:
    return all(c.ok for c in conditions)


def render(head_sha: str, conditions: list[Condition]) -> str:
    verdict = "🟢 自動でよい" if is_auto(conditions) else "👀 人が見る"
    lines = [f"- {'✅' if c.ok else '❌'} {c.text}" for c in conditions]
    return "\n".join(
        [
            MARKER,
            f"## 自動マージの判定：{verdict}",
            "",
            *lines,
            "",
            "CI の結果は、この判定に含まれません。",
            "",
            f"対象のコミット: {head_sha}",
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("number", type=int)
    args = parser.parse_args()

    repo = f"repos/{os.environ['GITHUB_REPOSITORY']}"
    allowed_paths = [p.strip() for p in os.environ["ALLOWED_PATHS"].splitlines() if p.strip()]
    pull = _gh(f"{repo}/pulls/{args.number}")
    head_sha = pull["head"]["sha"]
    files = _gh_list(f"{repo}/pulls/{args.number}/files")
    reviews = _gh_list(f"{repo}/pulls/{args.number}/reviews")
    # 名前を変えたファイルは、変更前の名前も判定に入れる（tf から docs へ移した場合など）
    names = [name for f in files for name in (f["filename"], f.get("previous_filename")) if name]
    conditions = judge(pull, allowed_paths, names, reviews)
    body = render(head_sha, conditions)
    print(body)
    if not args.dry_run:
        _post_comment(repo, args.number, body)

    # 手元で実行したときは GITHUB_OUTPUT がない
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as f:
            f.write(f"auto-merge={json.dumps(is_auto(conditions))}\nhead-sha={head_sha}\n")


def _judge_pull(pull: dict[str, Any]) -> Condition:
    if pull["user"]["type"] == "Bot":
        return Condition(False, "bot が作った PR（この判定の対象外）")
    if pull["draft"]:
        return Condition(False, "下書きの PR")
    if pull["base"]["ref"] != pull["base"]["repo"]["default_branch"]:
        return Condition(False, "デフォルトブランチ向けの PR ではない")
    return Condition(True, "デフォルトブランチ向けの PR で、下書きでも bot が作った PR でもない")


def _judge_files(allowed_paths: list[str], files: list[str]) -> Condition:
    directories = tuple(p for p in allowed_paths if p.endswith("/"))
    outside = [
        f
        for f in files
        # allowed-paths を広げる PR が、自分自身を「自動でよい」にできないようにする
        if f.startswith(".github/") or not (f.startswith(directories) or f in allowed_paths)
    ]
    if not files:
        return Condition(False, "変更したファイルがない")
    if not outside:
        return Condition(True, "変更したファイルは、すべて自動でよい範囲にある")
    listed = "、".join(f"`{f}`" for f in outside[:MAX_LISTED_FILES])
    rest = len(outside) - MAX_LISTED_FILES
    suffix = f" ほか{rest}件" if rest > 0 else ""
    return Condition(False, f"人が見るファイルを変えている：{listed}{suffix}")


def _judge_review(head_sha: str, reviews: list[dict[str, Any]]) -> Condition:
    claude = [
        r
        for r in reviews
        if r["user"] and r["user"]["login"] == BOT and r["body"].startswith("## Claude Review")
    ]
    if not claude:
        return Condition(False, "Claude のレビューがまだない")
    latest = max(claude, key=lambda r: r["submitted_at"])
    if latest["commit_id"] != head_sha:
        return Condition(
            False,
            "Claude のレビューが、最新のコミットを見ていない"
            "（`@claude review` とコメントすると、もう一度レビューされる）",
        )
    if "指摘はありません" not in latest["body"]:
        return Condition(False, "Claude のレビューに指摘がある")
    if "確認できなかったこと" in latest["body"]:
        return Condition(False, "Claude のレビューに「確認できなかったこと」がある")
    return Condition(True, "Claude のレビューが最新のコミットを見ていて、指摘がない")


def _post_comment(repo: str, number: int, body: str) -> None:
    comments = _gh_list(f"{repo}/issues/{number}/comments")
    mine = [c for c in comments if c["user"]["login"] == BOT and c["body"].startswith(MARKER)]
    if mine and mine[-1]["body"] == body:
        return
    # 前のコメントを書き換えないのは、位置が変わらず、やり取りが長い PR で GitHub に隠されるため
    _gh(f"{repo}/issues/{number}/comments", "-f", f"body={body}")
    for comment in mine:
        _gh("graphql", "-f", f"query={MINIMIZE}", "-f", f"id={comment['node_id']}")


def _gh(path: str, *args: str) -> Any:
    result = subprocess.run(["gh", "api", path, *args], check=True, stdout=subprocess.PIPE)
    return json.loads(result.stdout)


def _gh_list(path: str) -> list[dict[str, Any]]:
    # --paginate は使わない。ページごとの配列をつなげて返すかが、gh のバージョンで違うため
    items: list[dict[str, Any]] = []
    separator = "&" if "?" in path else "?"
    page = 1
    while True:
        batch = _gh(f"{path}{separator}per_page=100&page={page}")
        items += batch
        if len(batch) < 100:
            return items
        page += 1


if __name__ == "__main__":
    main()
