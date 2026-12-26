#!/usr/bin/env bash
# Terraform のファイル構成を、policy/terraform のポリシーで検査する（pre-commit のフック）。
#
# 変更したファイルではなく git 管理下の .tf をすべて渡す。変更したファイルだけでは、
# ポリシーを上げたときに既存の .tf が検査されないため。
# ディレクトリを conftest に渡すと .terraform/ の中の modules.json まで hcl2 で読まれて失敗するので、
# git ls-files で .tf だけに絞る。
set -euo pipefail

policy_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/../policy/terraform" && pwd)"

mapfile -t files < <(git ls-files '*.tf')
if [[ ${#files[@]} -eq 0 ]]; then
	exit 0
fi

# ファイルのパスをポリシーで使うので、1 回の入力にまとめる（--combine）
exec conftest test --parser hcl2 --combine --policy "$policy_dir" "${files[@]}"
