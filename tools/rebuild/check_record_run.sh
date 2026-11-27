#!/bin/sh
#
# Check a record-run log against the accepted result.
#
# Usage: sh tools/rebuild/check_record_run.sh OUTPUT [EXIT_CODE]
#
# Return 0 for an acceptable run, 1 for an unacceptable run, and 2 for a
# usage error.  A run is acceptable when its summary line reports a zero skip
# count, at least one progress line is not an unchanged skip, the only failure
# line is the known error_report record, and the process exit code is 0 or 1.

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
    echo "usage: sh tools/rebuild/check_record_run.sh OUTPUT [EXIT_CODE]" >&2
    exit 2
fi

output=$1
code=${2:-0}

if [ ! -f "$output" ]; then
    echo "check_record_run: no such log: $output" >&2
    exit 2
fi

if [ "$code" != 0 ] && [ "$code" != 1 ]; then
    echo "check_record_run: unexpected exit code: $code" >&2
    exit 1
fi

if ! grep '^[0-9][0-9]* records: [0-9][0-9]* pass, [0-9][0-9]* fail, 0 skip$' "$output" > /dev/null; then
    echo "check_record_run: no summary line with 0 skip" >&2
    exit 1
fi

progress=$(grep -c '^\[[0-9][0-9]*/[0-9][0-9]*\] ' "$output")
unchanged=$(grep '^\[[0-9][0-9]*/[0-9][0-9]*\] ' "$output" | grep -c 'the inputs are unchanged since the previous run')
if [ "$progress" -gt 0 ] && [ "$progress" -eq "$unchanged" ]; then
    echo "check_record_run: every record was unchanged" >&2
    exit 1
fi

if grep 'FAIL' "$output" | grep -v '0x10978 error_report: FAIL ' > /dev/null; then
    echo "check_record_run: an unexpected failure" >&2
    exit 1
fi

echo "check_record_run: acceptable"
exit 0
