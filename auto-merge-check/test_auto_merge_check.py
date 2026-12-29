from pathlib import Path

import auto_merge_check
import pytest
from auto_merge_check import judge, main, render

HEAD = "a" * 40
ALLOWED = ["src/", "docs/", "README.md"]


def review(body="指摘はありません", commit=HEAD, login="github-actions[bot]", at="2026-01-01"):
    return {
        "user": {"login": login},
        "body": f"## Claude Review\n\n{body}",
        "commit_id": commit,
        "submitted_at": at,
    }


def pull(user_type="User", draft=False, base="develop"):
    return {
        "user": {"type": user_type},
        "head": {"sha": HEAD},
        "draft": draft,
        "base": {"ref": base, "repo": {"default_branch": "develop"}},
    }


def verdict(files=("src/a.py",), reviews=None, **pull_options):
    conditions = judge(
        pull(**pull_options), ALLOWED, list(files), [review()] if reviews is None else reviews
    )
    return render(HEAD, conditions).splitlines()[1].split("：")[1]


AUTO = "🟢 自動でよい"
HUMAN = "👀 人が見る"


@pytest.fixture
def fake_github(monkeypatch, tmp_path):
    """src だけを変え、レビューも済んだ PR がある GitHub の代わり。"""
    state = {"comments": [], "minimized": [], "reviews": [review()]}

    def gh(path, *args):
        if path == "graphql":
            state["minimized"].append(args[-1].removeprefix("id="))
        elif args:
            add_comment(state, "github-actions[bot]", args[-1].removeprefix("body="))
        elif "/issues/" in path:
            return list(state["comments"])
        elif "/files" in path:
            return [{"filename": "src/a.py"}]
        elif "/reviews" in path:
            return state["reviews"]
        else:
            return pull()

    monkeypatch.setattr(auto_merge_check, "_gh", gh)
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setenv("ALLOWED_PATHS", "src/\n\n  README.md\n")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    monkeypatch.setattr("sys.argv", ["auto_merge_check.py", "1"])
    return state


def add_comment(state, login, body):
    node_id = f"node{len(state['comments'])}"
    state["comments"].append({"user": {"login": login}, "body": body, "node_id": node_id})


def test_auto_when_every_condition_is_met():
    files = ["src/a.py", "docs/sub/b.md", "README.md"]
    assert verdict(files) == AUTO


@pytest.mark.parametrize(
    "path",
    [
        ".github/workflows/ci.yml",
        "docs.md",
        "README.md.bak",
        "sub/README.md",
        "sub/src/a.py",
    ],
)
def test_human_when_a_file_outside_the_range_is_changed(path):
    assert verdict(["src/a.py", path]) == HUMAN


def test_human_when_no_file_is_changed():
    assert verdict([]) == HUMAN


def test_human_when_a_file_under_dot_github_is_changed_even_if_it_is_allowed():
    files = [".github/workflows/claude-review.yml"]
    conditions = judge(pull(), [".github/", *files], files, [review()])
    assert HUMAN in render(HEAD, conditions)


@pytest.mark.parametrize("options", [{"user_type": "Bot"}, {"draft": True}, {"base": "main"}])
def test_human_when_the_pull_request_itself_is_not_a_target(options):
    assert verdict(**options) == HUMAN


@pytest.mark.parametrize(
    "reviews",
    [
        [],
        [review(commit="b" * 40)],
        [review(login="someone")],
        [review("🔴 重要 0件、🟡 軽微 1件、🟣 既存 0件")],
        [review("指摘はありません\n\n確認できなかったこと\n- uv のバージョン")],
        [review(at="2026-01-01"), review("🔴 重要 1件", at="2026-01-02")],
    ],
    ids=["none", "old commit", "not the bot", "findings", "unverified", "newer has findings"],
)
def test_human_when_the_claude_review_is_not_clean(reviews):
    assert verdict(reviews=reviews) == HUMAN


def test_only_the_latest_claude_review_counts():
    old = review("🔴 重要 1件", at="2026-01-01")
    assert verdict(reviews=[review(at="2026-01-02"), old]) == AUTO


def test_comment_shows_the_failed_condition_and_the_commit():
    body = render(HEAD, judge(pull(), ALLOWED, ["tf/a.tf", "src/a.py"], [review()]))
    assert "- ❌ 人が見るファイルを変えている：`tf/a.tf`" in body
    assert f"対象のコミット: {HEAD}" in body


def test_new_verdict_is_posted_and_only_the_previous_verdicts_are_folded(fake_github):
    add_comment(fake_github, "someone", "<!-- auto-merge-check --> 引用")
    add_comment(fake_github, "github-actions[bot]", "<!-- terraform-plan:dev -->")
    main()
    fake_github["reviews"] = []
    main()

    assert AUTO in fake_github["comments"][2]["body"]
    assert HUMAN in fake_github["comments"][3]["body"]
    assert fake_github["minimized"] == ["node2"]


def test_nothing_is_posted_when_the_verdict_has_not_changed(fake_github):
    main()
    main()
    assert len(fake_github["comments"]) == 1
    assert fake_github["minimized"] == []


def test_no_file_is_allowed_when_the_allowed_paths_are_empty(fake_github, monkeypatch):
    monkeypatch.setenv("ALLOWED_PATHS", "\n")
    main()
    assert HUMAN in fake_github["comments"][0]["body"]


@pytest.mark.parametrize("text", ["## Claude Review", "指摘はありません", "確認できなかったこと"])
def test_the_judged_text_is_what_the_review_workflow_writes(text):
    workflow = Path(__file__).parents[1] / ".github/workflows/claude-review.yml"
    assert text in workflow.read_text(encoding="utf-8")


@pytest.mark.parametrize(("reviews", "expected"), [([review()], "true"), ([], "false")])
def test_output_is_the_verdict_and_the_judged_commit(fake_github, tmp_path, reviews, expected):
    fake_github["reviews"] = reviews
    main()
    output = (tmp_path / "output").read_text()
    assert output == f"auto-merge={expected}\nhead-sha={HEAD}\n"


def test_main_runs_without_the_output_file(fake_github, monkeypatch):
    monkeypatch.delenv("GITHUB_OUTPUT")
    main()
    assert len(fake_github["comments"]) == 1
