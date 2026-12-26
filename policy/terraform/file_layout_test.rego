package main

import rego.v1

tf_file(path, contents) := {"path": path, "contents": contents}

all_denies := ((deny_block_outside_dedicated_file | deny_unexpected_block_in_dedicated_file) | deny_unexpected_terraform_setting) | deny_root_module_only_file_in_child_module

variable_block := {"variable": {"foo": [{"type": "${string}"}]}}

output_block := {"output": {"foo": [{"value": "${var.foo}"}]}}

provider_block := {"provider": {"aws": [{"region": "${var.aws_region}"}]}}

resource_block := {"resource": {"aws_s3_bucket": {"foo": [{"bucket": "foo"}]}}}

versions_block := {"terraform": [{
	"required_version": ">= 1.17.0",
	"required_providers": [{"aws": {"source": "hashicorp/aws", "version": "~> 6.0"}}],
}]}

backend_block := {"terraform": [{"backend": {"s3": [{}]}}]}

data_block := {"data": {"aws_ssm_parameter": {"app_id": [{"name": "/app/x"}]}}}

ephemeral_block := {"ephemeral": {"aws_ssm_parameter": {"key": [{"arn": "arn:aws:ssm:x"}]}}}

moved_block := {"moved": [{"from": "${aws_s3_bucket.a}", "to": "${aws_s3_bucket.b}"}]}

import_block := {"import": [{"to": "${aws_s3_bucket.a}", "id": "a"}]}

removed_block := {"removed": [{"from": "${aws_s3_bucket.a}"}]}

test_root_module_with_recommended_layout_has_no_violation if {
	count(all_denies) == 0 with input as [
		tf_file("envs/dev/versions.tf", versions_block),
		tf_file("envs/dev/backend.tf", backend_block),
		tf_file("envs/dev/providers.tf", provider_block),
		tf_file("envs/dev/main.tf", resource_block),
		tf_file("envs/dev/variables.tf", variable_block),
		tf_file("envs/dev/outputs.tf", output_block),
	]
}

test_child_module_with_recommended_layout_has_no_violation if {
	count(all_denies) == 0 with input as [
		tf_file("modules/m/versions.tf", versions_block),
		tf_file("modules/m/main.tf", resource_block),
		tf_file("modules/m/variables.tf", variable_block),
		tf_file("modules/m/outputs.tf", output_block),
	]
}

test_resources_can_be_split_into_freely_named_files if {
	count(all_denies) == 0 with input as [tf_file("modules/m/scheduler.tf", object.union(resource_block, {"locals": [{"foo": "bar"}]}))]
}

test_variable_block_outside_variables_tf_is_denied if {
	deny_block_outside_dedicated_file == {"modules/m/main.tf: variable ブロックは [\"variables.tf\"] にだけ書けます"} with input as [tf_file("modules/m/main.tf", variable_block)]
}

test_provider_block_outside_providers_tf_is_denied if {
	deny_block_outside_dedicated_file == {"envs/dev/main.tf: provider ブロックは [\"providers.tf\"] にだけ書けます"} with input as [tf_file("envs/dev/main.tf", provider_block)]
}

test_terraform_block_outside_versions_tf_and_backend_tf_is_denied if {
	deny_block_outside_dedicated_file == {"envs/dev/main.tf: terraform ブロックは [\"backend.tf\", \"versions.tf\"] にだけ書けます"} with input as [tf_file("envs/dev/main.tf", versions_block)]
}

test_other_block_in_dedicated_file_is_denied if {
	deny_unexpected_block_in_dedicated_file == {"modules/m/variables.tf: variables.tf に書けるブロックは [\"variable\"] だけです(resource ブロックがあります)"} with input as [tf_file("modules/m/variables.tf", resource_block)]
}

test_backend_in_versions_tf_is_denied if {
	deny_unexpected_terraform_setting == {"envs/dev/versions.tf: terraform ブロックの backend は versions.tf に書けません(書けるもの: [\"required_providers\", \"required_version\"])"} with input as [tf_file("envs/dev/versions.tf", {"terraform": [object.union(versions_block.terraform[0], backend_block.terraform[0])]})]
}

test_required_version_in_backend_tf_is_denied if {
	deny_unexpected_terraform_setting == {"envs/dev/backend.tf: terraform ブロックの required_version は backend.tf に書けません(書けるもの: [\"backend\"])"} with input as [tf_file("envs/dev/backend.tf", {"terraform": [{"backend": {"s3": [{}]}, "required_version": ">= 1.17.0"}]})]
}

test_backend_tf_in_child_module_is_denied if {
	deny_root_module_only_file_in_child_module == {"modules/m/backend.tf: backend.tf は子モジュール(modules/ の下)には置けません"} with input as [tf_file("modules/m/backend.tf", backend_block)]
}

test_providers_tf_in_child_module_is_denied if {
	deny_root_module_only_file_in_child_module == {"modules/m/providers.tf: providers.tf は子モジュール(modules/ の下)には置けません"} with input as [tf_file("modules/m/providers.tf", provider_block)]
}

test_root_module_at_repository_root_can_have_backend_tf_and_providers_tf if {
	count(deny_root_module_only_file_in_child_module) == 0 with input as [
		tf_file("backend.tf", backend_block),
		tf_file("providers.tf", provider_block),
	]
}

test_modules_directory_at_any_depth_is_child_module if {
	deny_root_module_only_file_in_child_module == {"infra/modules/m/backend.tf: backend.tf は子モジュール(modules/ の下)には置けません"} with input as [tf_file("infra/modules/m/backend.tf", backend_block)]
}

test_directory_whose_name_only_contains_modules_is_not_child_module if {
	count(deny_root_module_only_file_in_child_module) == 0 with input as [tf_file("submodules/backend.tf", backend_block)]
}

test_file_directly_under_modules_directory_is_child_module if {
	deny_root_module_only_file_in_child_module == {"modules/providers.tf: providers.tf は子モジュール(modules/ の下)には置けません"} with input as [tf_file("modules/providers.tf", provider_block)]
}

test_providers_tf_can_have_data_and_ephemeral_blocks_for_provider_settings if {
	count(all_denies) == 0 with input as [tf_file("envs/dev/providers.tf", object.union(provider_block, object.union(data_block, ephemeral_block)))]
}

test_data_and_ephemeral_blocks_can_be_written_outside_providers_tf if {
	count(all_denies) == 0 with input as [tf_file("modules/m/main.tf", object.union(resource_block, object.union(data_block, ephemeral_block)))]
}

test_resource_block_in_providers_tf_is_denied if {
	deny_unexpected_block_in_dedicated_file == {"envs/dev/providers.tf: providers.tf に書けるブロックは [\"data\", \"ephemeral\", \"provider\"] だけです(resource ブロックがあります)"} with input as [tf_file("envs/dev/providers.tf", object.union(provider_block, resource_block))]
}

test_moved_import_and_removed_blocks_in_their_own_files_have_no_violation if {
	count(all_denies) == 0 with input as [
		tf_file("envs/dev/moved.tf", moved_block),
		tf_file("envs/dev/imports.tf", import_block),
		tf_file("envs/dev/removed.tf", removed_block),
	]
}

test_moved_import_and_removed_blocks_outside_their_own_files_are_denied if {
	deny_block_outside_dedicated_file == {
		"envs/dev/main.tf: moved ブロックは [\"moved.tf\"] にだけ書けます",
		"envs/dev/main.tf: import ブロックは [\"imports.tf\"] にだけ書けます",
		"envs/dev/main.tf: removed ブロックは [\"removed.tf\"] にだけ書けます",
	} with input as [tf_file("envs/dev/main.tf", object.union(moved_block, object.union(import_block, removed_block)))]
}

test_other_block_in_moved_tf_is_denied if {
	deny_unexpected_block_in_dedicated_file == {"envs/dev/moved.tf: moved.tf に書けるブロックは [\"moved\"] だけです(resource ブロックがあります)"} with input as [tf_file("envs/dev/moved.tf", object.union(moved_block, resource_block))]
}
