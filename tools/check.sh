#!/bin/sh
# Every check this repository runs, in one place, so the local command and the
# CI job cannot drift apart. No dependencies: a shell and python3.
#
# sh tools/check.sh
set -eu

rm -rf .coverage-raw
stdlib=$(python3 -c 'import sys; print(sys.prefix)')

echo "== tests, under the standard library's own tracer"
python3 -m trace --count --missing --coverdir .coverage-raw --ignore-dir "$stdlib" \
  --module unittest discover -s tests -t .

echo "== the model itself was executed"
if [ ! -f .coverage-raw/tanah.model.cover ]; then
  echo "no coverage record for tanah/model.py" >&2
  exit 1
fi

# Only this repository's own files are judged; anything the standard library
# imported along the way is not ours to cover.
find .coverage-raw -name '*.cover' ! -name 'tanah.*' ! -name 'tests.*' -delete

echo "== no unexecuted line in this repository"
if grep -rn '^>>>>>>' .coverage-raw; then
  echo "unexecuted lines are listed above" >&2
  exit 1
fi

echo "ok"
