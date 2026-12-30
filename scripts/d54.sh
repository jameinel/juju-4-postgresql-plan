#!/usr/bin/env bash
# The scoped D54 correctness scenario; see scripts/README.md.
# Usage: D54_OUT=DIR [JUJU=...] [JUJU_DATA=...] [D54_APT_PROXY=URL] \
#            d54.sh CONTROLLER PHASE
set -euo pipefail
umask 077

JUJU=${JUJU:-juju}
C=${1:?controller required}
PHASE=${2:?phase required}
A="$C:model-secrets-offer"
B="$C:model-secrets-consume"
# Later phases read the secret URI, relation ID and hook counts saved here.
OUT="${D54_OUT:?set D54_OUT to a private output directory}/$C"
mkdir -p "$OUT"

j() { timeout "${D54_COMMAND_TIMEOUT:-90}" "$JUJU" "$@"; }
fail() { echo "FAIL: $*" >&2; exit 1; }

wait_status() {
    local model=$1 filter=$2 deadline=$((SECONDS + 600)) rc
    while ((SECONDS < deadline)); do
        if j status -m "$model" --format=json > "$OUT/status.latest.json"; then
            rc=0
            jq -e "$filter" "$OUT/status.latest.json" >/dev/null || rc=$?
            if ((rc == 0)); then
                echo "Ready: $model"
                return
            fi
            ((rc == 1)) || fail "Invalid status assertion for $model"
            jq -c '{model: .model.name, units: [.applications[]?.units // {} | to_entries[] | {unit: .key, agent: .value["juju-status"].current, workload: .value["workload-status"].current, message: .value["workload-status"].message}]}' "$OUT/status.latest.json"
        else
            echo "API unavailable for $model; retrying" >&2
        fi
        sleep 10
    done
    fail "Timed out waiting for $model"
}

setup() {
    local m cfg=()
    if [[ -n ${D54_APT_PROXY:-} ]]; then
        cfg=(--config "apt-http-proxy=$D54_APT_PROXY" --config apt-https-proxy=DIRECT)
    fi
    for m in model-secrets-offer model-secrets-consume; do
        j add-model -c "$C" "$m" --no-switch "${cfg[@]}"
    done
    j deploy -m "$A" ubuntu --channel latest/stable --revision 79 --base ubuntu@24.04
    j deploy -m "$A" juju-qa-dummy-source dummy-source --channel latest/stable --revision 6 --base ubuntu@22.04
    j deploy -m "$B" juju-qa-dummy-sink dummy-sink --channel latest/stable --revision 7 --base ubuntu@22.04 -n 2
    j offer -c "$C" admin/model-secrets-offer.dummy-source:sink
    j consume -m "$B" "$C:admin/model-secrets-offer.dummy-source"
    j relate -m "$B" dummy-sink:source dummy-source:sink
    j config -m "$A" dummy-source token=foobar
}

ready() {
    wait_status "$A" '
      (.applications | keys) == ["dummy-source","ubuntu"] and
      (.applications["dummy-source"].units | keys) == ["dummy-source/0"] and
      (.applications.ubuntu.units | keys) == ["ubuntu/0"] and
      all(.applications[].units[];
        .["juju-status"].current == "idle" and
        .["workload-status"].current == "active") and
      .offers["dummy-source"]["active-connected-count"] == 1'
    cp "$OUT/status.latest.json" "$OUT/offer.ready.json"
    wait_status "$B" '
      (.applications | keys) == ["dummy-sink"] and
      (.applications["dummy-sink"].units | keys) ==
        ["dummy-sink/0","dummy-sink/1"] and
      all(.applications["dummy-sink"].units[];
        .["juju-status"].current == "idle" and
        (.["workload-status"].current == "active" or
          (.["workload-status"].current == "waiting" and
           .["workload-status"].message == "Waiting for token"))) and
      .["application-endpoints"]["dummy-source"]["application-status"].current
        == "active"'
    cp "$OUT/status.latest.json" "$OUT/consume.ready.json"
    jq -c '.applications["dummy-sink"].units | with_entries(.value |= .["workload-status"])' "$OUT/consume.ready.json"
}

exec_raw() {
    local model=$1 unit=$2
    shift 2
    EXEC_RC=0
    EXEC_JSON=$(j exec -m "$model" --unit "$unit" --format=json -- "$@") || EXEC_RC=$?
    if ! jq -e 'type == "object" and length == 1 and
      all(.[]; (.results["return-code"] | type) == "number")' \
      <<<"$EXEC_JSON" >/dev/null; then
        echo "$EXEC_JSON" >&2
        fail "Missing or malformed task result for $unit (CLI status $EXEC_RC)"
    fi
}

exec_ok() {
    exec_raw "$@"
    if ((EXEC_RC != 0)) ||
      ! jq -e 'all(.[]; .results["return-code"] == 0)' <<<"$EXEC_JSON" >/dev/null; then
        echo "$EXEC_JSON" >&2
        fail "Unexpected exec failure on $2 (CLI status $EXEC_RC)"
    fi
    jq -r '.[] | .results.stderr // "" | select(length > 0)' <<<"$EXEC_JSON" >&2
    jq -r '.[].results.stdout // ""' <<<"$EXEC_JSON"
}

get_value() {
    local unit=$1 want=$2
    shift 2
    local value
    value=$(exec_ok "$B" "$unit" secret-get --format=json --label=d54 "$@")
    jq -e --arg want "$want" '. == {foo:$want}' <<<"$value" >/dev/null ||
      fail "Unexpected secret content on $unit: $value"
    echo "Secret $unit: $want ${*:-tracked}"
}

hook_count() {
    local unit=$1
    j show-status-log -m "$B" "$unit" --format=json -n 500 |
      jq -er --arg id "$BARE" '
        if type != "array" then error("status history is not an array")
        else [.[] | select(.message != null) |
          select(.message | contains("running secret-changed hook")) |
          select(.message | contains($id))] | length end'
}

secrets() {
    local marker uri relation unit count previous stable deadline
    marker=$(exec_ok "$A" ubuntu/0 sh -c "printf '%s\\n' 'd54-$C' > /tmp/d54-marker; cat /tmp/d54-marker")
    [[ $marker == "d54-$C" ]] || fail "Exec marker mismatch"
    [[ ! -e "$OUT/secret-uri" ]] || fail "Secret phase already started; refusing duplicate secret creation"
    uri=$(exec_ok "$A" dummy-source/0 secret-add foo=bar)
    [[ $uri == secret:* && ! $uri =~ [[:space:]] ]] || fail "Invalid secret URI"
    printf '%s\n' "$uri" > "$OUT/secret-uri"
    relation=$(j show-unit -m "$A" dummy-source/0 --format=json |
      jq -er '[.["dummy-source/0"]["relation-info"][] |
        select(.endpoint == "sink") | .["relation-id"]] |
        if length == 1 and (.[0] | type) == "number" then .[0]
        else error("expected one source relation") end')
    printf '%s\n' "$relation" > "$OUT/relation-id"
    exec_ok "$A" dummy-source/0 secret-grant "$uri" -r "$relation"
    BARE=${uri##*/}
    BARE=${BARE#secret:}
    for unit in dummy-sink/0 dummy-sink/1; do
        get_value "$unit" bar "$uri"
        get_value "$unit" bar
        previous=-1
        stable=0
        deadline=$((SECONDS + 600))
        while ((SECONDS < deadline)); do
            count=$(hook_count "$unit")
            if [[ $count == "$previous" ]]; then
                stable=$((stable + 1))
            else
                stable=0
            fi
            ((stable >= 2)) && break
            previous=$count
            sleep 5
        done
        ((stable >= 2)) || fail "Hook baseline did not stabilize for $unit"
        printf '%s\n' "$count" > "$OUT/baseline-${unit##*/}"
        echo "Stable secret-changed baseline $unit: $count"
    done
    exec_ok "$A" dummy-source/0 secret-set "$uri" foo=bar2
    for unit in dummy-sink/0 dummy-sink/1; do
        previous=$(cat "$OUT/baseline-${unit##*/}")
        deadline=$((SECONDS + 600))
        count=$(hook_count "$unit")
        while ((count <= previous && SECONDS < deadline)); do
            sleep 5
            count=$(hook_count "$unit")
        done
        ((count > previous)) || fail "No rotation hook for $unit"
        echo "Rotation notified $unit: $previous -> $count"
        get_value "$unit" bar
        get_value "$unit" bar2 --peek
        get_value "$unit" bar
    done
    get_value dummy-sink/0 bar2 --refresh
    get_value dummy-sink/0 bar2
    get_value dummy-sink/1 bar
    get_value dummy-sink/1 bar2 --peek
    get_value dummy-sink/1 bar
}

wait_access() {
    local want=$1 unit deadline rc stdout stderr task_rc
    for unit in dummy-sink/0 dummy-sink/1; do
        deadline=$((SECONDS + 600))
        while ((SECONDS < deadline)); do
            exec_raw "$B" "$unit" secret-get --format=json --label=d54 "$URI"
            task_rc=$(jq -r '.[].results["return-code"]' <<<"$EXEC_JSON")
            stdout=$(jq -r '.[].results.stdout // ""' <<<"$EXEC_JSON")
            stderr=$(jq -r '.[].results.stderr // ""' <<<"$EXEC_JSON")
            if ((task_rc != 0)); then
                [[ $stderr == *"permission denied"* ]] ||
                  fail "Unexpected secret-access error on $unit: $EXEC_JSON"
                if [[ $want == denied ]]; then
                    echo "Access denied as required: $unit (task code $task_rc)"
                    break
                fi
            else
                ((EXEC_RC == 0)) || fail "CLI failed despite successful task"
                jq -e '. == {foo:"bar2"}' <<<"$stdout" >/dev/null ||
                  fail "Incorrect restored secret content: $stdout"
                if [[ $want == allowed ]]; then
                    echo "Access restored as required: $unit"
                    break
                fi
            fi
            sleep 5
        done
        ((SECONDS < deadline)) || fail "Secret access did not become $want for $unit"
    done
}

recheck() {
    local marker
    wait_status "$C:controller" '
      (.applications.controller.units | keys) == ["controller/0"] and
      .applications.controller.units["controller/0"]["juju-status"].current == "idle" and
      .applications.controller.units["controller/0"]["workload-status"].current == "active"'
    ready
    marker=$(exec_ok "$A" ubuntu/0 cat /tmp/d54-marker)
    [[ $marker == "d54-$C" ]] || fail "Exec marker did not survive restart"
    URI=$(cat "$OUT/secret-uri")
    RELATION=$(cat "$OUT/relation-id")
    get_value dummy-sink/0 bar2
    get_value dummy-sink/1 bar
    get_value dummy-sink/1 bar2 --peek
    get_value dummy-sink/1 bar
    get_value dummy-sink/1 bar2 --refresh
    get_value dummy-sink/1 bar2
    j suspend-relation -m "$A" "$RELATION"
    wait_access denied
    j resume-relation -m "$A" "$RELATION"
    wait_access allowed
    exec_ok "$A" dummy-source/0 secret-revoke "$URI" --relation "$RELATION"
    wait_access denied
    ready
}

teardown_apps() {
    j remove-relation -m "$B" dummy-sink:source dummy-source:sink
    wait_status "$B" '
      ((.applications["dummy-sink"].relations // {}) | has("source") | not)'
    wait_status "$A" '
      ((.applications["dummy-source"].relations // {}) | has("sink") | not)'
    j remove-saas -m "$B" dummy-source
    wait_status "$B" '
      ((.["application-endpoints"] // {}) | has("dummy-source") | not)'
    teardown_after_saas
}

teardown_after_saas() {
    wait_status "$A" '
      .offers["dummy-source"] != null and
      (.offers["dummy-source"]["active-connected-count"] // 0) == 0'
    j switch "$A"
    j remove-offer -c "$C" admin/model-secrets-offer.dummy-source --yes
    wait_status "$A" '(.offers // {} | length) == 0'
    j remove-application -m "$B" dummy-sink --no-prompt
    wait_status "$B" '
      (.applications // {} | length) == 0 and
      (.machines // {} | length) == 0'
    j remove-application -m "$A" ubuntu dummy-source --no-prompt
    wait_status "$A" '
      (.applications // {} | length) == 0 and
      (.machines // {} | length) == 0'
}

# On 4.2 the controller is the jujud snap; jujuagentd is the machine agent.
restart() {
    local instance units=(snap.jujud.jujud.service jujuagentd-machine-0.service)
    instance=$(j status -m "$C:controller" --format=json |
      jq -er '.machines["0"]["instance-id"]')
    lxc exec "$instance" -- systemctl restart "${units[@]}"
    lxc exec "$instance" -- systemctl is-active "${units[@]}"
}

destroy_models() {
    D54_COMMAND_TIMEOUT=600 j destroy-model "$B" --no-prompt
    j models -c "$C"
    D54_COMMAND_TIMEOUT=600 j destroy-model "$A" --no-prompt
    j models -c "$C"
}

case "$PHASE" in
    setup) setup ;;
    ready) ready ;;
    secrets) secrets ;;
    restart) restart ;;
    recheck) recheck ;;
    teardown-apps) teardown_apps ;;
    teardown-after-saas) teardown_after_saas ;;
    destroy-models) destroy_models ;;
    all)
        for phase in setup ready secrets restart recheck teardown-apps destroy-models; do
            "$0" "$C" "$phase"
        done ;;
    *) fail "Unknown phase: $PHASE" ;;
esac
echo "PASS $C $PHASE"
