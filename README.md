# actions

Shared GitHub Actions reusable workflows, composite actions and pre-commit hooks.

## Workflows

### リリース

SemVer のタグと GitHub リリースを扱うワークフロー群。

| ワークフロー | 説明 |
|---|---|
| `label-pr-by-title.yml` | PR のタイトル（Conventional Commits）から、種類に応じたラベルを付ける。タイトルの形が違うときは失敗する |
| `next-tag.yml` | 前のタグからの PR のラベルで次の SemVer のバージョンを決め、タグを打つ |
| `create-release.yml` | タグから GitHub リリースを作る（リリースノートは自動生成） |
| `release-pr.yml` | develop → main のリリース PR を、次のバージョンとリリースノートで作る（すでにあれば更新する） |
| `back-merge.yml` | main を develop に取り込む（main → develop の PR を作り、マージコミットでマージする） |

### 依存関係

| ワークフロー | 説明 |
|---|---|
| `update-otel-lambda-layers.yml` | OTel のコミュニティの Lambda レイヤー（Python 計装・Collector）の新しいバージョンが出ていたら、レイヤーの ARN と `pyproject.toml` の OTel の依存を上げる PR を作る |

### 自動マージ

| ワークフロー | 説明 |
|---|---|
| `auto-merge.yml` | 条件を満たす Dependabot の PR に、GitHub の auto-merge を予約する（満たさなければ解除する） |

| composite action | 説明 |
|---|---|
| `auto-merge-check` | 人が作った PR を自動でマージしてよいかを判定し、PR のコメントに表示する（マージはしない） |

### レビュー

| ワークフロー | 説明 |
|---|---|
| `claude-review.yml` | Claude が PR をレビューし、まとめとインラインコメントを1つのレビューとして付ける |

### このリポジトリの CI

再利用ワークフローではなく、このリポジトリ自身で動くワークフロー。

| ワークフロー | 説明 |
|---|---|
| `actionlint.yml` | ワークフローに変更のある PR で、すべてのワークフローを [actionlint](https://github.com/rhysd/actionlint) で検査する（手動でも実行できる） |
| `conftest.yml` | `policy/` や pre-commit のフックに変更のある PR で、ポリシーの書式とテストを [conftest](https://www.conftest.dev/) で検査する（手動でも実行できる） |
| `pytest.yml` | Python のスクリプトに変更のある PR で、書式を [ruff](https://docs.astral.sh/ruff/) で、動きを [pytest](https://docs.pytest.org/) で検査する（手動でも実行できる） |

## pre-commit のフック

| フック | 説明 |
|---|---|
| `terraform-file-layout` | Terraform のブロックを決まったファイルに書いているかを検査する |

### Terraform のファイル構成（`terraform-file-layout`）

[HashiCorp のスタイルガイド](https://developer.hashicorp.com/terraform/language/style)に合わせたファイル構成になっているかを、`policy/terraform` のポリシーで検査する。

| ファイル | 書けるもの | ルートモジュール | 子モジュール（`modules/` の下） |
|---|---|---|---|
| `versions.tf` | `terraform` ブロック（`required_version` と `required_providers` だけ） | 置く | 置く |
| `backend.tf` | `terraform` ブロック（`backend` だけ） | 置く | 置けない |
| `providers.tf` | `provider` ブロックと、provider の設定に使う値を読む `data`・`ephemeral` ブロック | 置く | 置けない |
| `variables.tf` | `variable` ブロックだけ | 置く | 置く |
| `outputs.tf` | `output` ブロックだけ | 置く | 置く |
| `moved.tf` | `moved` ブロックだけ | 置く | 置く |
| `imports.tf` | `import` ブロックだけ | 置く | 置く |
| `removed.tf` | `removed` ブロックだけ | 置く | 置く |
| 上記以外（`main.tf` や、`network.tf` のように論理的なまとまりで分けたファイル） | `resource`・`data`・`ephemeral`・`module`・`locals` など、上のファイルに決まっていないブロック | 置く | 置く |

- `variable`・`output`・`provider`・`terraform`・`moved`・`import`・`removed` のブロックは、上の表のファイルにしか書けない
- `moved`・`import`・`removed` は、リソースの移動・取り込み・state から外す作業のためのブロックなので、作業が終わったらファイルごと消せるように分ける
- 子モジュールに `provider` ブロックがあると、呼び出し側で `count`・`for_each`・`depends_on` を使えず、呼び出しを消したときにリソースを削除する provider もなくなるため、`backend.tf`・`providers.tf` はルートモジュールにだけ置く
- 検査するのは git 管理下のすべての `.tf`。変更したファイルだけでは、フックのバージョンを上げたときに既存の `.tf` が検査されないため

[conftest](https://www.conftest.dev/) を使うので、フックを使うリポジトリで conftest を入れておく（pre-commit は入れない）。

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/zaki3mymy/actions
    rev: <コミットの SHA>
    hooks:
      - id: terraform-file-layout
```

`rev` は、`pre-commit autoupdate --bleeding-edge --freeze --repo https://github.com/zaki3mymy/actions` で main の最新のコミットに上げられる。

## 使い方

各リポジトリに薄いラッパーワークフローを置いて呼び出す。

### PR のタイトルからラベルを付ける（`label-pr-by-title.yml`）

PR のタイトルから、種類に応じたラベルを付ける。タイトルは `<type>(<scope>)!: <説明>` の形にする。`(<scope>)` と `!` は省略でき、説明は日本語でよい。形が違うときは、チェックが失敗する。

- 使える type: `feat` `fix` `docs` `style` `refactor` `perf` `test` `build` `ci` `chore` `revert` `release`
- develop から main へのリリース PR は `release: ...` にする。

タイトルに合わせて、次のラベルを付ける。タイトルを変えたら、合わなくなったラベルは外す（外すのはこの4つだけ）。

| タイトル | ラベル | 使いみち |
|---|---|---|
| `feat!:` など `!` 付き | `breaking` | リリースノートの「破壊的変更」、メジャーを上げる |
| `feat:` | `feat` | リリースノートの「新機能」、マイナーを上げる |
| `fix:` | `fix` | リリースノートの「バグ修正」 |
| `release:` | `skip-release-notes` | リリースノートに載せない |

Dependabot と fork の PR は、トークンが読み取り専用なのでラベルは付けない（タイトルのチェックだけを行う）。

```yaml
# .github/workflows/label-pr-by-title.yml
name: Label PR by Title
run-name: "Label PR by Title: ${{ github.event.pull_request.title }} (#${{ github.event.pull_request.number }})"

on:
  pull_request:
    types: [opened, edited, reopened, synchronize]

jobs:
  label-pr-by-title:
    permissions:
      pull-requests: write
    uses: zaki3mymy/actions/.github/workflows/label-pr-by-title.yml@main
```

### 次のバージョンのタグ（`next-tag.yml`）

前のタグからのコミットに含まれる PR のラベルを見て、次の SemVer のバージョンを決め、注釈付きのタグを打つ。本番のデプロイが成功した後などに呼び、打ったタグを出力する。

| 前のタグからの PR | 次のバージョン |
|---|---|
| `breaking` のラベルがある | メジャーを上げる（v1.2.3 → v2.0.0） |
| `feat` のラベルがある | マイナーを上げる（v1.2.3 → v1.3.0） |
| それ以外 | パッチを上げる（v1.2.3 → v1.2.4） |

- `skip-release-notes` の PR（develop から main へのリリース PR など）は数えない。中身の個々の PR は、マージコミットで main に入るので、前のタグからのコミットに含まれる（リリース PR をスカッシュマージすると、中身の PR が数えられなくなる）。
- 対象のコミットにすでに SemVer のタグがあれば、それを出力して新しいタグは打たない（再実行しても重複しない）。
- 数える PR がなければ、タグを打たない（出力は空）。
- 前のタグには、正式なタグ（`-rc.1` などが付かないもの）だけを使う。タグが1つもなければ `initial-version`（既定は `v0.0.1`）を打つ。
- `GITHUB_TOKEN` で push したタグでは、タグの push で動くほかのワークフローは起動しない。タグを使う処理は、呼び出し元で出力のタグを使って行う。

| 入力 | 既定 | 内容 |
|---|---|---|
| `ref` | 呼び出したワークフローのコミット | タグを打つコミット |
| `initial-version` | `v0.0.1` | タグがまだ1つもないときに打つバージョン |
| `push` | `true` | `false` のときは、次のバージョンを決めて出力するだけで、タグは打たない |
| `tag` | （空） | 指定すると、PR のラベルからバージョンを決めずに、このタグを打つ。前のタグより新しいバージョンであること |

| 出力 | 内容 |
|---|---|
| `tag` | 打ったタグ（`push: false` のときは打つ予定のタグ、対象のコミットにすでにタグがあればそのタグ）。打たないときは空 |
| `previous-tag` | 対象のコミットまでに打たれた、最新の正式なタグ（対象のコミットのタグを含む）。タグが1つもなければ空 |

```yaml
# CD（.github/workflows/cd.yml）の最後に足す例
  tag:
    needs: deploy
    if: github.ref_name == 'main'
    permissions:
      contents: write
    uses: zaki3mymy/actions/.github/workflows/next-tag.yml@main

  release:
    needs: tag
    if: needs.tag.outputs.tag != ''
    permissions:
      contents: write
    uses: zaki3mymy/actions/.github/workflows/create-release.yml@main
    with:
      tag: ${{ needs.tag.outputs.tag }}
```

デプロイの前にバージョンを知りたいとき（ドキュメントに埋め込むなど）は、2回に分けて呼ぶ。1回目は `push: false` でバージョンを決めるだけにし、2回目はその値を `tag` に渡してタグを打つ。2回目で計算し直さないので、デプロイしたものと打つタグが必ず一致する。

```yaml
  version:
    if: github.ref_name == 'main'
    permissions:
      contents: write
    uses: zaki3mymy/actions/.github/workflows/next-tag.yml@main
    with:
      push: false

  deploy:
    needs: version
    # 打たないとき（数える PR がないとき）は、前のタグを使う
    env:
      VERSION: ${{ needs.version.outputs.tag || needs.version.outputs.previous-tag }}
    # ...

  tag:
    needs: [version, deploy]
    if: needs.version.outputs.tag != ''
    permissions:
      contents: write
    uses: zaki3mymy/actions/.github/workflows/next-tag.yml@main
    with:
      tag: ${{ needs.version.outputs.tag }}
```

### リリース（`create-release.yml`）

タグから GitHub リリースを作る。リリースノートは GitHub の自動生成を使い、呼び出し元のリポジトリの `.github/release.yml` で、PR のラベルごとの見出しに振り分ける。

- タグは作成済みであること（`--verify-tag` を付けるので、タグがなければ失敗する）。
- タグは SemVer の形（`v1.2.3`、`v1.2.3-rc.1`）であること。`-` の付くタグはプレリリースにする。
- 同じタグのリリースがすでにあれば、何もせずに成功する。
- ノートの生成に使われるのは、**タグのコミットにある** `.github/release.yml`。タグのコミットにこのファイルがないと、ノートは見出しなしの一覧になる。
- `GITHUB_TOKEN` で push したタグでは、ほかのワークフローが起動しない。ワークフローの中でタグを打つときは、タグの push を待たずに、同じワークフローからこのワークフローを呼ぶ。

手でタグを push したときにリリースを作るラッパーの例：

```yaml
# .github/workflows/release.yml
name: Release
run-name: "Release: ${{ github.ref_name }}"

on:
  push:
    tags:
      - "v*.*.*"

jobs:
  release:
    permissions:
      contents: write
    uses: zaki3mymy/actions/.github/workflows/create-release.yml@main
    with:
      tag: ${{ github.ref_name }}
```

`.github/release.yml` の例：

```yaml
changelog:
  exclude:
    labels:
      - skip-release-notes
  categories:
    - title: 💥 破壊的変更
      labels:
        - breaking
    - title: 🚀 新機能
      labels:
        - feat
    - title: 🐛 バグ修正
      labels:
        - fix
    - title: 📦 依存関係の更新
      labels:
        - dependencies
    - title: 🔧 その他
      labels:
        - "*"
```

### リリース PR（`release-pr.yml`）

develop → main のリリース PR を作る。「リリースする」と決めたときに、ラッパーを手で実行する。

- 次のバージョンは `next-tag.yml` を `push: false` で呼んで決める（タグは打たない。タグは main のデプロイの後に CD が打つ）。
- タイトルは `release: <次のバージョン> (develop → main)`。本文は、前のタグからの PR を `.github/release.yml` の見出しに振り分けたリリースノート。
- develop → main の PR がすでに開いていれば、タイトルと本文を最新にする。前のタグから数える PR がなければ、PR を作らない。
- PR は GitHub App のトークンで作る（`GITHUB_TOKEN` で作った PR では CI が起動しないため）。App は `back-merge.yml` と同じものを使う。
- マージは人が「Create a merge commit」で行う（スカッシュすると、中身の PR が `next-tag.yml` で数えられなくなる）。

| 入力 | 既定 | 内容 |
|---|---|---|
| `from` | `develop` | リリースする開発のブランチ（PR の head） |
| `to` | `main` | リリース先のブランチ（PR の base） |

| 出力 | 内容 |
|---|---|
| `tag` | リリースする次のバージョン。リリースするものがなければ空 |

```yaml
# .github/workflows/release-pr.yml
name: Create release PR

on:
  workflow_dispatch:

jobs:
  release-pr:
    permissions:
      contents: write
    uses: zaki3mymy/actions/.github/workflows/release-pr.yml@main
    secrets:
      BACK_MERGE_APP_CLIENT_ID: ${{ secrets.BACK_MERGE_APP_CLIENT_ID }}
      BACK_MERGE_APP_PRIVATE_KEY: ${{ secrets.BACK_MERGE_APP_PRIVATE_KEY }}
```

### main を develop に取り込む（`back-merge.yml`）

タグは main のマージコミットに打つので、main を develop に取り込んで、develop の履歴からもタグを辿れるようにする。本番のリリースの後に、CD から呼ぶ。

- main と同じコミットを指す一時的なブランチ（`back-merge/<sha>`）から、develop への PR を作り、マージコミットでマージする。develop がすでに main を含んでいれば、何もしない。
- PR の作成とマージは、取り込み専用の GitHub App のトークンで行う。develop への PR をスカッシュだけに制限していても、App を develop の ruleset の対象外（`bypass_mode = "exempt"`）にしておけば、マージコミットでマージできる（個人アカウントのリポジトリでは、`GITHUB_TOKEN` をバイパスに入れられないため）。
- PR には `skip-release-notes` を付ける（次のバージョンの計算とノートに含めない）。
- 自動でマージできないとき（コンフリクトなど）は、PR を開いたまま残してジョブを失敗させる。PR はリポジトリのオーナーにアサインする。

| 入力 | 既定 | 内容 |
|---|---|---|
| `from` | `main` | 取り込む元のブランチ（リリース先） |
| `to` | `develop` | 取り込む先のブランチ（開発のブランチ） |

```yaml
# CD（.github/workflows/cd.yml）の最後に足す例
  back-merge:
    needs: deploy
    if: github.ref_name == 'main'
    permissions:
      contents: read
    uses: zaki3mymy/actions/.github/workflows/back-merge.yml@main
    secrets:
      BACK_MERGE_APP_CLIENT_ID: ${{ secrets.BACK_MERGE_APP_CLIENT_ID }}
      BACK_MERGE_APP_PRIVATE_KEY: ${{ secrets.BACK_MERGE_APP_PRIVATE_KEY }}
```

### OTel の Lambda レイヤーを上げる（`update-otel-lambda-layers.yml`）

[opentelemetry-lambda](https://github.com/open-telemetry/opentelemetry-lambda) の Python 計装レイヤーと Collector レイヤーの新しいバージョンが出ていたら、呼び出し元のリポジトリでレイヤーを上げる PR を作る。Dependabot はレイヤーの ARN を見ないので、その代わり。

- 最新のバージョンは `layer-python/*`・`layer-collector/*` のタグで決める。どちらも今の ARN と同じなら、何もしない。
- `terraform-files` の中のレイヤーの ARN（`…:layer:opentelemetry-python-0_22_0:1` など）を書き換える。リージョン・アカウント・Collector のアーキテクチャは今の ARN のものを使い、ARN の最後のレイヤーのバージョンはリリースノートに載っている ARN から取る。
- `pyproject.toml` の `opentelemetry-*` の依存を、Python 計装レイヤーのタグの `requirements.txt`（layer-python/0.22.0 までは `nodeps-requirements.txt` も）のバージョンに `==` で固定し、`uv lock` する。ローカルと本番のバージョンをそろえるため。レイヤーに無い `opentelemetry-instrumentation-*`（アプリが自分のレイヤーで足す urllib など）は、レイヤーの `opentelemetry-distro` と同じバージョンにする。layer-python/0.23.0 から `requirements.txt` に `opentelemetry-instrumentation` の行が無いが、`opentelemetry-distro` は `opentelemetry-instrumentation` を同じバージョンの `==` で求めるので、同じバージョンになる。レイヤーの `requirements.txt` や `uv.lock` の `opentelemetry-instrumentation` が `opentelemetry-distro` と違うときは失敗する。
  - 呼び出し元では、Dependabot の `uv` で `opentelemetry-*` を `ignore` にしておく（このワークフロー以外で上がらないようにする）。
  - `uv lock` に使う uv のバージョンは、呼び出し元の `pyproject.toml`（または `uv.toml`）の `[tool.uv] required-version` で決まる（setup-uv が読む。無ければ最新）。uv のバージョンが変わると `uv.lock` の書き方（`revision`）が変わることがあるので、呼び出し元で `required-version` を書いておく。
- Python 計装レイヤー（タグのリリースの `opentelemetry-python-layer.zip`）の `.pyc` の Python のバージョンと、呼び出し元の Terraform の Lambda のランタイム（`runtime = "python3.x"`）を比べ、違えば警告を出す（PR の本文の先頭と、ワークフローの警告・サマリー）。`.pyc` はそれを作った Python でしか使えず、`/opt` は書き込めないので、違うランタイムではコールドスタートのたびにレイヤーのモジュールをコンパイルし直して遅くなる（エラーにはならないので気づきにくい）。ランタイムは自動では上げない（`.python-version`・`requires-python`・Containerfile・AWS provider など、合わせて確かめることが多いため）。PR を作らない（すでに最新の）ときも、ずれていれば警告を出す。
- PR は `update-otel-lambda-layers` のブランチから作る。すでに開いていれば、push し直して更新する。PR の作成は GitHub App のトークンで行う（`GITHUB_TOKEN` で作った PR では CI が起動しないため）。どの App を使うかは呼び出し元が決めて、シークレットの `PR_APP_CLIENT_ID`・`PR_APP_PRIVATE_KEY` で渡す。App に要る権限は Contents と Pull requests の write だけで、ruleset の対象外にする必要はない。依存の更新の PR を作るための App を用意し、使うリポジトリにだけインストールする。

opentelemetry-lambda のリリースは、[feed-release-invoke-workflow](https://github.com/zaki3mymy/feed-release-invoke-workflow) の `repository_dispatch` で知る想定。どの言語のレイヤーのリリースでも起動されるが、このワークフローで最新のタグを見るので問題ない。取りこぼしに備えて、`schedule` でも定期的に動かす。

| 入力 | 既定 | 内容 |
|---|---|---|
| `terraform-files` | （必須） | レイヤーの ARN が書かれた Terraform のファイル（スペースか改行で区切る） |
| `python-project` | `.` | `pyproject.toml` と `uv.lock` があるディレクトリ |
| `base` | `main` | PR の向き先のブランチ |

```yaml
# .github/workflows/update-otel-lambda-layers.yml
name: Update OTel Lambda layers

on:
  repository_dispatch:
    types: [otel-lambda-release]
  schedule:
    - cron: "17 0 * * 1"
  workflow_dispatch:

concurrency:
  group: update-otel-lambda-layers

jobs:
  update:
    permissions:
      contents: read
    uses: zaki3mymy/actions/.github/workflows/update-otel-lambda-layers.yml@main
    with:
      terraform-files: tf/main.tf
    secrets:
      PR_APP_CLIENT_ID: ${{ secrets.DEPENDENCY_UPDATER_APP_CLIENT_ID }}
      PR_APP_PRIVATE_KEY: ${{ secrets.DEPENDENCY_UPDATER_APP_PRIVATE_KEY }}
```

### Dependabot の PR の自動マージ（`auto-merge.yml`）

条件を満たす Dependabot の PR に、GitHub の auto-merge を予約する。マージそのものは、ruleset の必須チェックがそろった時点で GitHub が行う（[zaki3mymy/nandemo-oshirase#171](https://github.com/zaki3mymy/nandemo-oshirase/issues/171)）。

- 対象は、Dependabot が作り、Dependabot が更新した PR だけ。ほかの PR には何もせず、人が手で予約した auto-merge にも触らない。
- 次をすべて満たせば予約し（`gh pr merge --auto --squash`）、どれかを満たさなければ解除する（予約されているときだけ）。
  - 向き先がデフォルトブランチ（develop と main で運用するリポジトリでは develop）
  - 呼び出し元のチェック（`checks-result`）が `success`
  - メジャーアップデートを含まない（Dependabot のコミットメッセージの `update-type` で判定。グループの PR は、どれか 1 つでもメジャーなら対象外。nix のように `update-type` が無いものはメジャーとして扱わない）
  - terraform に影響がない（plan が成功して差分がない。CI の対象のファイルが変わっておらず plan がスキップされた場合も含む）
- 判定の結果と、予約しなかった理由をジョブのサマリーに出す。
- 予約に失敗したときは、5 秒おきに最大 5 回まで試す（直前に別の PR がマージされたときなど、PR の状態が変わる途中で予約が一時的に拒否されることがあるため）。
- 予約と解除は、merge の GitHub App のトークンで行う。`GITHUB_TOKEN` でマージすると push のイベントが発火せず、マージ後の CD が動かないため。App は ruleset の対象外にしない（対象外にすると、必須チェックを待たずにマージされる）。App に要る権限は Contents・Pull requests・Workflows の write。

呼び出し元で用意するもの。

- マージの前に通すチェックの結果を `checks-result` に渡す。ruleset の必須チェックにしているジョブの結果を渡すと、判定と GitHub のマージの条件がそろう。いくつものジョブがあるときは、結果をまとめるジョブ（`if: always()` で動かし、どれかが失敗・キャンセルなら失敗にする）を作り、それを必須チェックにして渡すとよい。
- terraform plan を `-detailed-exitcode` で実行し、差分の有無（`true` / `false`）をジョブの出力にする。
- リポジトリの設定で auto-merge を許可する（`allow_auto_merge`）。
- merge の App を、Dependabot secrets に登録する（Dependabot が起動したワークフローには、Actions secrets が渡されないため）。

| 入力 | 既定 | 内容 |
|---|---|---|
| `checks-result` | （必須） | マージの前に通すチェックのジョブの結果（`needs.<job>.result`） |
| `terraform-plan-result` | （必須） | terraform plan のジョブの結果（`needs.<job>.result`） |
| `terraform-has-changes` | （空） | plan に差分があるか（`true` / `false`） |

```yaml
# CI（.github/workflows/ci.yml）の最後に足す例
  auto-merge:
    name: Auto-merge
    # チェックが失敗したときや plan がスキップされたときも、予約の解除や判定のために動かす
    if: always() && github.event_name == 'pull_request'
    # checks は、ruleset の必須チェックにしているジョブ（例）
    needs: [checks, terraform-plan]
    permissions:
      contents: read
      pull-requests: read
    uses: zaki3mymy/actions/.github/workflows/auto-merge.yml@main
    with:
      checks-result: ${{ needs.checks.result }}
      terraform-plan-result: ${{ needs.terraform-plan.result }}
      terraform-has-changes: ${{ needs.terraform-plan.outputs.has_changes }}
    secrets:
      AUTO_MERGE_APP_CLIENT_ID: ${{ secrets.AUTO_MERGE_APP_CLIENT_ID }}
      AUTO_MERGE_APP_PRIVATE_KEY: ${{ secrets.AUTO_MERGE_APP_PRIVATE_KEY }}
```

### 人が作った PR の自動マージの判定（`auto-merge-check`）

人が作った PR を自動でマージしてよいかを判定し、PR のコメントに表示する。マージはしない。自動でよい PR の一覧を出力するので、マージするかは呼び出し元で決める。

- デフォルトブランチ向けの開いている PR を、呼ばれるたびにすべて判定する。コメントで起動した `claude-review.yml` が終わったときは、イベントに PR の番号が入らないため。bot の PR は対象外。
- 次をすべて満たすと「自動でよい」、1つでも満たさないと「人が見る」と表示する。
  - 変えたファイルが、すべて `allowed-paths` にある
  - `ci-check-name` のチェックが成功している
  - `claude-review.yml` のレビューが最新のコミットを見ていて、指摘も「確認できなかったこと」もない
- 判定が変わると新しくコメントし、前のコメントを折りたたむ。
- `workflow_run` で起動する。デフォルトブランチのワークフローが使われるので、PR の中で `allowed-paths` を広げても、その PR の判定は変わらない。
- `allowed-paths` に `.github/` を入れない。入れると、条件を緩める PR も「自動でよい」になる。

| 入力 | 既定 | 内容 |
|---|---|---|
| `allowed-paths` | （必須） | 自動でマージしてよいファイル（改行で区切る）。`/` で終わるものはディレクトリの下すべて、それ以外はそのファイルだけを表す |
| `ci-check-name` | （必須） | 成功していることを確かめるチェックの名前（ruleset の必須チェックにしているジョブなど） |

```yaml
# .github/workflows/auto-merge-check.yml
name: Auto-merge check

on:
  workflow_run:
    workflows: [CI, Claude review] # CI と、claude-review.yml を呼ぶワークフローの name
    types: [completed]

permissions: {}

concurrency:
  group: auto-merge-check

jobs:
  check:
    runs-on: ubuntu-latest
    # PR に「@claude review」以外のコメントが付いたときは、レビューがスキップされて終わる。判定は変わらない
    if: github.event.workflow_run.conclusion != 'skipped'
    permissions:
      checks: read # CI の結果を読むため
      pull-requests: write # 判定をコメントするため
    steps:
      - uses: zaki3mymy/actions/auto-merge-check@main
        with:
          ci-check-name: CI result
          allowed-paths: |
            src/
            docs/
            README.md
```

| 出力 | 内容 |
|---|---|
| `auto-merge-pulls` | 自動でよいと判定した PR（下書きを除く）の一覧の JSON（例: `[{"number": 1, "head_sha": "..."}]`）。なければ `[]` |

呼び出し元でマージするときは、判定の後にプッシュされたコミットをマージしないように、`head_sha` を指定する。トークンは `GITHUB_TOKEN` ではなく GitHub App のものを使う（`GITHUB_TOKEN` でマージすると、push のイベントが発火せず、マージ後の CD が動かないため）。

```yaml
      # 判定のステップに id: check を付けておく
      - name: Merge
        if: steps.check.outputs.auto-merge-pulls != '[]'
        env:
          GH_TOKEN: ${{ steps.app-token.outputs.token }}
          PULLS: ${{ steps.check.outputs.auto-merge-pulls }}
        run: |
          jq -r '.[] | "\(.number) \(.head_sha)"' <<< "$PULLS" | while read -r number head_sha; do
            gh pr merge "$number" --repo "$GITHUB_REPOSITORY" --squash --match-head-commit "$head_sha"
          done
```

コメントせずに結果だけを見るには、手元で `--dry-run` と PR の番号を付けて実行する。

```bash
GITHUB_REPOSITORY=<owner>/<repo> CI_CHECK_NAME="CI result" ALLOWED_PATHS=$'src/\ndocs/\nREADME.md' \
  python3 auto-merge-check/auto_merge_check.py --dry-run <PR の番号>
```

### Claude による PR のレビュー（`claude-review.yml`）

Claude が PR をレビューし、まとめと指摘（インラインコメント）を1つのレビューとして付ける。

- 動くのは、PR を作ったときと、リポジトリのオーナーが PR に `@claude review` とコメントしたとき。フォークの PR はレビューしない。bot の PR は、作ったときにはレビューしない。
- PR 全体から軽微な指摘を探すのは、初回のレビューだけ。2回目からは、直っていない指摘、前回のレビューの後の変更で入った問題、Terraform の plan で初めて分かった問題と、PR 全体の重要な不具合だけを報告する。
- 重要度、書き方、どのリポジトリでも見る点は、ワークフローのプロンプトに書いてある。リポジトリごとの観点（避けたいこと、特に注意する場所など）は、呼び出し元の `REVIEW.md` に書く（なくても動く）。共通の観点と違うときは、`REVIEW.md` が優先される。
- 外部の仕様を確かめるために、公開リポジトリのファイルと、公式のドキュメントの一部だけは読める。読めるドメインは、ワークフローの `ALLOWED_WEBFETCH` に書いてある。
- 必須チェックにはしない（サブスクリプションの利用枠を使い切ったときに、マージできなくなるため）。
- `issue_comment` のワークフローは、デフォルトブランチのものが動く。呼び出し元の変更を `@claude review` で試せるのは、デフォルトブランチにマージした後。

CI が Terraform の plan を PR にコメントしていれば、`@claude review` のときに plan も確かめる。plan のコメントは、次の形にする（PR を作ったときのレビューは plan より先に終わることが多いので、plan が付いた後に `@claude review` とコメントする）。

- `github-actions`（`GITHUB_TOKEN`）が投稿する。ほかの人が投稿した偽の plan は読まない。
- 本文を `<!-- terraform-plan:<環境など> -->` で始める。
- 本文に `対象のコミット: <PR の head の SHA>` を書く。レビューするコミットと違う plan や、書かれていない plan は使わない。

```yaml
# .github/workflows/claude-review.yml
name: Claude review
run-name: "Claude review: #${{ github.event.pull_request.number || github.event.issue.number }}"

on:
  pull_request:
    types: [opened]
    branches: [develop] # リリース PR は、develop に入るときにレビュー済みなので対象にしない
  issue_comment:
    types: [created]

permissions: {}

jobs:
  review:
    permissions:
      contents: read
      pull-requests: write
    uses: zaki3mymy/actions/.github/workflows/claude-review.yml@main
    secrets:
      CLAUDE_CODE_OAUTH_TOKEN: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}
```

## 必要なシークレット

| シークレット | 説明 |
|---|---|
| `BACK_MERGE_APP_CLIENT_ID` | `release-pr.yml`・`back-merge.yml` で使う GitHub App の Client ID（App ID とは別の値） |
| `BACK_MERGE_APP_PRIVATE_KEY` | 上の GitHub App の秘密鍵 |
| `PR_APP_CLIENT_ID` | `update-otel-lambda-layers.yml` で PR を作る GitHub App の Client ID。呼び出し元が、依存の更新用の App（例: リポジトリのシークレット `DEPENDENCY_UPDATER_APP_CLIENT_ID`）を渡す |
| `PR_APP_PRIVATE_KEY` | 上の GitHub App の秘密鍵（例: `DEPENDENCY_UPDATER_APP_PRIVATE_KEY`） |
| `AUTO_MERGE_APP_CLIENT_ID` | `auto-merge.yml` で auto-merge を予約・解除する GitHub App（merge の App）の Client ID。呼び出し元の Dependabot secrets に登録する |
| `AUTO_MERGE_APP_PRIVATE_KEY` | 上の GitHub App の秘密鍵 |
| `CLAUDE_CODE_OAUTH_TOKEN` | `claude-review.yml` で Claude のサブスクリプションを使うためのトークン。`claude setup-token` で発行する |
