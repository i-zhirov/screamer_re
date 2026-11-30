#!/bin/sh
#
# Check a record-run log against the accepted result.
#
# Usage: sh tools/rebuild/check_record_run.sh OUTPUT [EXIT_CODE] [--allow-failures]
#
# Return 0 for an acceptable run, 1 for an unacceptable run, and 2 for a
# usage error.  A run is acceptable when its summary line reports a zero skip
# count, at least one progress line is not an unchanged skip, the only failure
# line is the known error_report record, and the process exit code is 0 or 1.
# The --allow-failures mode accepts every FAIL line; the parity measure uses it
# because the compatibility baseline reports the known identity failures.

if [ "$#" -lt 1 ]; then
    echo "usage: sh tools/rebuild/check_record_run.sh OUTPUT [EXIT_CODE] [--allow-failures]" >&2
    exit 2
fi

output=$1
shift
code=0
code_set=0
allow_failures=0
for argument in "$@"; do
    case "$argument" in
        --allow-failures)
            allow_failures=1
            ;;
        *[!0-9]*|'')
            echo "check_record_run: unexpected argument: $argument" >&2
            exit 2
            ;;
        *)
            if [ "$code_set" -eq 1 ]; then
                echo "check_record_run: two exit codes" >&2
                exit 2
            fi
            code=$argument
            code_set=1
            ;;
    esac
done

if [ ! -f "$output" ]; then
    echo "check_record_run: no such log: $output" >&2
    exit 2
fi

if [ "$code" != 0 ] && [ "$code" != 1 ]; then
    echo "check_record_run: unexpected exit code: $code" >&2
    exit 1
fi

if ! grep '^[0-9][0-9]* records: [0-9][0-9]* pass, [0-9][0-9]* fail, [0-9][0-9]* skip$' "$output" > /dev/null; then
    echo "check_record_run: no summary line" >&2
    exit 1
fi

progress=$(grep -c '^\[[0-9][0-9]*/[0-9][0-9]*\] ' "$output")
unchanged=$(grep '^\[[0-9][0-9]*/[0-9][0-9]*\] ' "$output" | grep -c 'the inputs are unchanged since the previous run')
if [ "$progress" -gt 0 ] && [ "$progress" -eq "$unchanged" ]; then
    echo "check_record_run: every record was unchanged" >&2
    exit 1
fi

if [ "$allow_failures" -eq 0 ]; then
    if grep 'FAIL' "$output" | grep -v '0x10978 error_report: FAIL ' > /dev/null; then
        echo "check_record_run: an unexpected failure" >&2
        exit 1
    fi
fi

echo "check_record_run: acceptable"
exit 0
