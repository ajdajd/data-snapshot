#!/usr/bin/env bash
set -euo pipefail

release_dir=$(realpath -m "${1:?Pass an empty output directory}")
cd "$(git rev-parse --show-toplevel)"
mkdir -p "$release_dir"
if [[ -n $(ls -A "$release_dir") ]]; then
    printf '%s\n' "The release directory must be empty: $release_dir" >&2
    exit 1
fi

# Only committed-path names are used for project sources, even in a dirty checkout.
git ls-files -z -- pyproject.toml uv.lock LICENSE src/data_snapshot/__init__.py \
    src/data_snapshot/structured_data_extraction src/data_snapshot/structured_data_reviewer \
    | tar --null -T - -cf - | tar -C "$release_dir" -xf -
cp deploy/huggingface/{Dockerfile,README.md,serve.py,storage_probe.py} "$release_dir/"
git rev-parse HEAD > "$release_dir/SOURCE_BASE_COMMIT"
