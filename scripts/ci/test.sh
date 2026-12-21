#!/usr/bin/env bash
set -euo pipefail
umask 077
post_internal() {
    local path=$1 body=$2
    shift 2
    curl -fsS "$@" -H 'Content-Type: application/json' --data '{"info":{"server_id":"00000000-0000-4000-8000-000000000001","client_ip":"127.0.0.1","client_port":8080},"data":'"$body"'}' "http://127.0.0.1:8080/$path"
}
export MODE=$1
case "$MODE" in unit|direct|relay|auto|mixed|restart) ;; *) exit 2;; esac
export PGHOST=127.0.0.1 PGPORT=5432 PGUSER=unispy PGDATABASE=unispy_ci
export PGOPTIONS="-c search_path=gamespy,common" PYTHONPATH="$PWD/src"
: "${PGPASSWORD:?Set the disposable PostgreSQL password}"
unset UNISPY_RELAY_PAIR UNISPY_RELAY_QR UNISPY_RELAY_RESTART
CI_WORK=$(mktemp -d)
export CI_WORK
report="$PWD/reports/$MODE"
mkdir -p "$report"
children=()
cleanup() {
    rc=$?
    trap - EXIT
    set +e
    for ((i=${#children[@]}-1;i>=0;i--)); do
        kill "${children[i]}" 2>/dev/null
        wait "${children[i]}" 2>/dev/null
    done
    if ((rc)); then
        # Only expose exception classes and test markers, never request bodies.
        grep -hoE '^([a-zA-Z.]+(Error|Exception):|FAIL [[:alnum:]_ ]+)' "$CI_WORK"/*.log | sort | uniq -c >"$report/errors.txt"
    fi
    echo "$MODE exit code $rc" | tee -a "$report/status.txt" >>"${GITHUB_STEP_SUMMARY:-/dev/stdout}"
    if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then
        if [[ -s $report/sdk.txt ]]; then sed 's/^/- /' "$report/sdk.txt" >>"$GITHUB_STEP_SUMMARY"; fi
        if [[ -s $report/coverage.txt ]]; then echo "Line coverage $(cat "$report/coverage.txt")%" >>"$GITHUB_STEP_SUMMARY"; fi
    fi
    rm -rf "$CI_WORK"
    exit "$rc"
}
trap cleanup EXIT
# Mirror the runtime packages in the role-specific Docker stages.
for role in frontends backends; do
    mkdir "$CI_WORK/$role"
    ln -s "$PWD/src/core" "$PWD/src/$role" "$CI_WORK/$role/"
done
mkdir -p "$CI_WORK/backends/frontends/library"
ln -s "$PWD/src/frontends/verification" "$CI_WORK/backends/frontends/"
ln -s "$PWD/src/frontends/library/passwords.py" "$CI_WORK/backends/frontends/library/"
if [[ $MODE == unit ]]; then
    python scripts/database/test_migrations.py
    python scripts/ci/prepare.py
    python scripts/ci/import_style.py
    run_suites() {
        local runner=$1 selection=$2
        shift 2
        local -a suites
        python -m "$runner" "$selection" > "$CI_WORK/suites"
        mapfile -t suites < "$CI_WORK/suites"
        (( ${#suites[@]} > 0 ))
        local config=config
        case $runner in frontends.*) config=frontend-config;; backends.*) config=backend-config;; esac
        python -m coverage run "$@" --source=src scripts/ci/launch.py "$CI_WORK/$config" xmlrunner -o "$report" "${suites[@]}"
    }
    (
        PYTHONPATH="$CI_WORK/frontends" run_suites frontends.tests.test_runner --list
    )
    PYTHONPATH="$CI_WORK/backends" run_suites backends.tests.test_runner --list --append
    run_suites tests.test_runner --integration-only --append
    python -m coverage html -d "$report/html"
    python -m coverage xml -o "$report/coverage.xml"
    python -m coverage report --format=total | tee "$report/coverage.txt"
    exit
fi
sdk=$(realpath "$2")
root=$PWD
export TMPDIR=$CI_WORK
# The pinned SDK leaves ReportPacket.porttype unset in SendReportPacket.
# Make GP (zero) deterministic for the pair probe on all runner stacks.
python scripts/ci/sdk_web.py "$sdk/Samples/headless/web.c" >"$CI_WORK/web.c"
gcc() {
    local -a args=("$@")
    for i in "${!args[@]}"; do
        if [[ ${args[i]} == Samples/headless/web.c ]]; then
            args[i]="$CI_WORK/web.c"
        fi
    done
    case " $* " in
        *" Samples/headless/pair.c "*) command gcc -ftrivial-auto-var-init=zero "$@" ;;
        *) command gcc "${args[@]}" ;;
    esac
}
export -f gcc
bash "$sdk/Samples/headless/build.sh" >"$CI_WORK/build.log"
unset -f gcc
bin=$(sed -n 's/^SDK binaries: //p' "$CI_WORK/build.log")
test -s "$bin/auth.pem"
python scripts/ci/prepare.py "$bin"
(
    cd "$sdk"
    gcc -I. -ffunction-sections -fdata-sections -Wl,--gc-sections "$root/scripts/ci/chat.c" \
        common/{gsAvailable,gsPlatformSocket,gsPlatformUtil,gsStringUtil,darray,hashtable,gsMemory,gsDebug,gsAssert,md5c}.c \
        Chat/{chatCallbacks,chatChannel,chatCrypt,chatHandlers,chatMain,chatSocket}.c -o "$bin/chat-login" -lm
)
backend() {
    PYTHONPATH="$CI_WORK/backends" python scripts/ci/launch.py "$CI_WORK/backend-config" uvicorn backends.routers.home:app --port 8080 >>"$CI_WORK/backend.log" 2>&1 &
    children+=("$!")
    post_internal health/ready '{}' --retry 20 --retry-connrefused --retry-delay 1 >/dev/null
}
wait_log() {
    for _ in {1..100}; do
        if [[ -f $1 ]] && grep -q "$2" "$1"; then return; fi
        sleep 0.2
    done
    echo "Timed out waiting for $2" >&2
    return 1
}
relay_frontend() {
    relay_index=${#children[@]}
    PYTHONPATH="$CI_WORK/frontends" python scripts/ci/launch.py "$CI_WORK/relay-config" frontends.gamespy.protocols.quic_relay.applications.server_launcher >>"$CI_WORK/relay.log" 2>&1 &
    children+=("$!")
}
backend
# GameSpy NATNEG also handles gameplay on the same registration.
frontend_entry=frontends.app
expected_online=10
if [[ $MODE == direct ]]; then
    python -c 'from frontends.library.network.tls.identity import CERTIFICATE_PEM; import sys; sys.stdout.buffer.write(CERTIFICATE_PEM)' > "$CI_WORK/web.pem"
    frontend_entry=scripts/ci/frontend.py
    expected_online=57
fi
PYTHONPATH="$CI_WORK/frontends" python -u scripts/ci/launch.py "$CI_WORK/frontend-config" "$frontend_entry" >"$CI_WORK/frontend.log" 2>&1 &
children+=("$!")
wait_log "$CI_WORK/frontend.log" 'Server successfully launched'
for _ in {1..50}; do
    online=$(post_internal services '{}' | python -c 'import json,sys;print(sum(r["online"] for r in json.load(sys.stdin)))')
    [[ $online == "$expected_online" ]] && break
    sleep .2
done
[[ $online == "$expected_online" ]] || { echo "Expected $expected_online services, got $online" >&2; exit 1; }
players() {
    local player_entry=frontends.app
    for i in 2 3; do
        # Exercise both the compatibility entry point and the container entry point.
        if [[ $i == 3 ]]; then player_entry=frontends.gamespy.protocols.quic_relay.applications.player_launcher; fi
        PYTHONPATH="$CI_WORK/frontends" python -u scripts/ci/launch.py "$CI_WORK/player$i-config" "$player_entry" >"$CI_WORK/player$i.log" 2>&1 &
        children+=("$!")
        wait_log "$CI_WORK/player$i.log" 'QUIC relay ready'
    done
}
if [[ $MODE != direct ]]; then
    relay_frontend
    players
    export UNISPY_RELAY_PAIR=1 UNISPY_RELAY_QR=1
fi
if [[ $MODE == restart ]]; then
    for role in 0 1; do
        UNISPY_RELAY_RESTART=1 timeout 55 "$bin/pair" gmtest "$role" >"$CI_WORK/pair$role.log" 2>&1 &
        pair[$role]=$!
        children+=("$!")
    done
    for role in 0 1; do wait_log "$CI_WORK/pair$role.log" 'large datagrams'; done
    kill -KILL "${children[relay_index]}"
    wait "${children[relay_index]}" || true
    children[relay_index]=''
    kill -KILL "${children[0]}"
    wait "${children[0]}" || true
    children[0]=''
    backend
    relay_frontend
    for role in 0 1; do
        wait "${pair[role]}"
        [[ $(grep -c 'large datagrams' "$CI_WORK/pair$role.log") == 2 ]]
    done
    echo 'PASS relay frontend and backend restart' | tee -a "$report/sdk.txt"
    exit 0
fi
bash "$sdk/Samples/headless/run-live.sh" "$bin" >"$CI_WORK/sdk.log" 2>&1
grep '^PASS ' "$CI_WORK/sdk.log" | tee "$report/sdk.txt"
[[ $(wc -l <"$report/sdk.txt") -eq 11 ]]
# UDP reports can reach the database after the SDK process exits.
for _ in {1..40}; do
    count=$(psql -XAt -v ON_ERROR_STOP=1 -c "select count(distinct (cookie,client_index)) from gamespy.nat_result_caches where cookie in (666,667) and is_success")
    [[ $count == 4 ]] && break
    sleep .25
done
echo "Successful NATNEG reports $count/4"
if [[ $count != 4 ]]; then
    psql -Xc 'select cookie, client_index, is_success from gamespy.nat_result_caches limit 10'
    exit 1
fi
if [[ $MODE == auto ]]; then
    for i in 2 3; do
        grep -q 'QUIC peer path active' "$CI_WORK/player$i.log"
        grep -q 'QUIC peer gameplay received' "$CI_WORK/player$i.log"
    done
elif [[ $MODE != direct ]]; then
    if grep -qE 'QUIC peer path active|QUIC peer gameplay received'  "$CI_WORK"/player*.log; then exit 1; fi
fi
psql -X -v ON_ERROR_STOP=1 -c "insert into gamespy.subprofiles(profile_id,unique_nick,namespace_id,partner_id,product_id) select id,'UniqueSeven',7,0,0 from gamespy.profiles where nick='sdkuser'"
for kind in unique profile zero; do
    timeout 10 "$bin/chat-login" "$kind"
    echo "PASS chat $kind" | tee -a "$report/sdk.txt"
done

if [[ $MODE == direct ]]; then
    python scripts/ci/launch.py "$CI_WORK/config" scripts/ci/protocols_live.py | tee -a "$report/sdk.txt"
    python scripts/ci/launch.py "$CI_WORK/config" scripts/ci/dwc_live.py | tee -a "$report/sdk.txt"
    services='{"protocol":"gamespy","name":"WebServices","online":true}'
    post_internal services "$services" | python -c 'import json,sys; assert sorted(s["listening_port"] for s in json.load(sys.stdin)) == [18080, 18443]'
    result=$(curl --max-time 10 -fsS http://127.0.0.1:18080/st_highscore/top_1.txt)
    [[ $result == 0 ]]
    result=$(curl --max-time 10 -fsS --cacert "$CI_WORK/web.pem" https://127.0.0.1:18443/st_highscore/top_1.txt)
    [[ $result == 0 ]]
    kill -TERM "${children[1]}"
    wait "${children[1]}"
    children[1]=''
    [[ $(post_internal services "$services") == '[]' ]]
    [[ $(post_internal services '{"protocol":"dwc","online":true}' ) == '[]' ]]
    [[ $(post_internal services '{"online":true}' ) == "[]" ]]
    echo 'PASS WebServices registration, direct HTTPS and shutdown' | tee -a "$report/sdk.txt"
fi
