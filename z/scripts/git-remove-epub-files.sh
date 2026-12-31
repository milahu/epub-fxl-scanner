#!/usr/bin/env bash

# remove EPUB files from the git repo history

# this is useful to update the EPUB files and keep the git repo small

set -eux

main_branch="main"

backup_branch="bak-$main_branch-$(date +%Y%m%dT%H%M%S)"

echo "creating backup branch $backup_branch"
git branch "$backup_branch"

exec git filter-repo --refs "$main_branch" --invert-paths --path OEBPS/ --path META-INF/container.xml --path index.xhtml --path mimetype "$@"
