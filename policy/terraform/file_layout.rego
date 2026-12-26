package main

import rego.v1

# 中身を決めているファイルと、そのファイルに書けるブロック。
# 「variables.tf には variable だけ」と「variable は variables.tf にだけ」を
# 別々の表で持つと同じ情報を二重に管理することになるため、この表 1 つから両方を判定する。
# terraform ブロックは versions.tf と backend.tf の 2 つに分けるので、ブロック → ファイルではなく
# ファイル → ブロックの向きで持つ。
block_by_dedicated_file := {
	"variables.tf": "variable",
	"outputs.tf": "output",
	"providers.tf": "provider",
	"versions.tf": "terraform",
	"backend.tf": "terraform",
	# リソースの移動・取り込み・state から外す作業のブロックは、作業が終わったらファイルごと消せるように分ける
	"moved.tf": "moved",
	"imports.tf": "import",
	"removed.tf": "removed",
}

# 中身を決めているファイルに、そのファイルのブロックのほかに書けるブロック。
# provider の設定に使う値（認証情報など）を読む data・ephemeral は、provider の近くにあるほうが読みやすい。
# これらのブロックはほかのファイルにも書けるので、block_by_dedicated_file とは分ける
extra_blocks_by_dedicated_file := {"providers.tf": {"data", "ephemeral"}}

# terraform ブロックの中で、ファイルごとに書ける設定
terraform_settings_by_file := {
	"versions.tf": {"required_version", "required_providers"},
	"backend.tf": {"backend"},
}

# 子モジュールに provider ブロックがあると、呼び出し側で count / for_each / depends_on を使えず、
# 呼び出しを消したときにリソースを削除する provider もなくなるため、ルートモジュールにだけ置く
root_module_only_files := {"backend.tf", "providers.tf"}

deny_block_outside_dedicated_file contains msg if {
	some file in input
	name := file_name(file.path)
	some block, _ in file.contents
	expected_files := {f | some f, b in block_by_dedicated_file; b == block}
	count(expected_files) > 0
	not name in expected_files

	msg := sprintf("%s: %s ブロックは %v にだけ書けます", [file.path, block, sort(expected_files)])
}

deny_unexpected_block_in_dedicated_file contains msg if {
	some file in input
	name := file_name(file.path)
	allowed_blocks := {block_by_dedicated_file[name]} | object.get(extra_blocks_by_dedicated_file, name, set())
	some block, _ in file.contents
	not block in allowed_blocks

	msg := sprintf("%s: %s に書けるブロックは %v だけです(%s ブロックがあります)", [file.path, name, sort(allowed_blocks), block])
}

deny_unexpected_terraform_setting contains msg if {
	some file in input
	name := file_name(file.path)
	allowed_settings := terraform_settings_by_file[name]
	some terraform_block in file.contents.terraform
	some setting, _ in terraform_block
	not setting in allowed_settings

	msg := sprintf("%s: terraform ブロックの %s は %s に書けません(書けるもの: %v)", [file.path, setting, name, sort(allowed_settings)])
}

deny_root_module_only_file_in_child_module contains msg if {
	some file in input
	is_child_module(file.path)
	name := file_name(file.path)
	name in root_module_only_files

	msg := sprintf("%s: %s は子モジュール(modules/ の下)には置けません", [file.path, name])
}

# Rego には basename 相当の組み込み関数がないため、正規表現で最後の / までを消す
file_name(path) := regex.replace(path, `^.*/`, "")

is_child_module(path) if regex.match(`(^|/)modules/`, path)
