#!/bin/sh
# Every check this repository runs, in one place, so the local command and the
# CI job cannot drift apart. No dependencies: a shell and python3.
#
# sh tools/check.sh
set -eu

rm -rf .coverage-raw
stdlib=$(python3 -c 'import sys; print(sys.prefix)')

echo "== tests, under the standard library's own tracer"
python3 -m trace --count --missing --coverdir .coverage-raw \
  --ignore-dir "$stdlib" --ignore-dir "$(pwd)/.coverage-raw" \
  --module unittest discover -s tests -t .

echo "== every model file was executed"
for file in tanah/*.py; do
  cover=".coverage-raw/tanah.$(basename "$file" .py).cover"
  if [ ! -f "$cover" ]; then
    echo "no coverage record for $file" >&2
    exit 1
  fi
done

echo "== no unexecuted line in this repository"
if grep -rn '^>>>>>>' .coverage-raw/*.cover; then
  echo "unexecuted lines are listed above" >&2
  exit 1
fi

echo "ok"
