#!/bin/sh
set -eu
image=$(awk '/image: prom\/prometheus:/ {print $2}' compose.observability.yml)
check() {
    docker run --rm --pull=never --network=none --read-only --cap-drop=ALL \
        --security-opt=no-new-privileges --tmpfs /tmp:rw,nosuid,nodev,noexec,size=64m,mode=1777 \
        -v "$PWD/infra/monitoring:/etc/prometheus:ro" \
        -w /etc/prometheus --entrypoint /bin/promtool "$image" "$@"
}
check check config prometheus.yml
check test rules alerts.test.yml

if [ "${1:-}" = "--outage" ]; then
    # No interfaces except loopback. A missing scrape is the intended fault.
    node=$(docker run -d --rm --pull=never --network=none --read-only --cap-drop=ALL \
        --security-opt=no-new-privileges --tmpfs /prometheus:rw,nosuid,nodev,noexec,size=64m,mode=1777 \
        -v "$PWD/infra/monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro" \
        -v "$PWD/infra/monitoring/alerts.yml:/etc/prometheus/alerts.yml:ro" \
        -v /dev/null:/etc/prometheus/verity-password:ro "$image" \
        --config.file=/etc/prometheus/prometheus.yml --storage.tsdb.path=/prometheus)
    trap 'docker stop "$node" >/dev/null' EXIT
    for tick in $(seq 1 26); do
        sleep 5
        rows=$(docker exec "$node" /bin/promtool query instant http://127.0.0.1:9090 \
            'ALERTS{alertname="VerityScrapeUnavailable",alertstate="firing",instance="api:8080"}')
        if printf '%s' "$rows" | grep -q 'ALERTS{.*alertstate="firing".*instance="api:8080"'; then
            printf '%s\n' "$rows"
            echo "PASS scrape outage observed at poll $tick"
            exit 0
        fi
    done
    echo "Expected firing scrape alert" >&2
    exit 1
fi
