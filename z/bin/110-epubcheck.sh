#!/usr/bin/env bash

# check unpacked epub files

# this requires epubveri 0.63.0
# https://github.com/veripublica/epubveri/issues/156

set -eu

export LANG=C

# cd "$(dirname "$0")/.."

epubveri --ignore-undeclared-files -i .
