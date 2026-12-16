#!/usr/bin/env bash
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true ]] || { echo "Requires an isolated Actions runner"; exit 1; }
version=$(python3 scripts/ci/package.py)
out=$PWD/dist
python3 scripts/ci/package.py "$out/deployment"
for role in backend frontend; do
    image="unispy-$role:$version"
    docker build --target "$role" -f docker/Dockerfile -t "$image" \
        --label "org.opencontainers.image.version=$version" \
        --label "org.opencontainers.image.revision=$GITHUB_SHA" .
    file="$out/unispy-$role-$version.tar.gz"
    docker image save "$image" | gzip -1 > "$file"
    docker image rm "$image"
    docker image load -i "$file"
    docker run --rm "$image" sh -ec \
        "test -d core && test -d ${role}s && test ! -d ${role}s/tests && test ! -d tests"
done
docker run --rm "unispy-backend:$version" test ! -d frontends
docker run --rm "unispy-frontend:$version" test ! -d backends
docker pull postgres:14
docker pull redis:7
docker image save postgres:14 redis:7 | gzip -1 > "$out/deployment/infrastructure.tar.gz"
docker image rm postgres:14 redis:7
docker image load -i "$out/deployment/infrastructure.tar.gz"
cd "$out/deployment"
sha256sum infrastructure.tar.gz > SHA256SUMS
(cd .. && sha256sum unispy-*.tar.gz) >> SHA256SUMS

# Generate secrets only in a disposable copy, never in the upload directory.
smoke=$(mktemp -d)
# Let the runner own the bind mount so it can unlink container-written logs.
mkdir "$smoke/log"
cp -r common docker configure.py SHA256SUMS "$smoke/"
ln -s "$out"/unispy-*.tar.gz "$out/deployment/infrastructure.tar.gz" "$smoke/"
cd "$smoke"
sha256sum -c SHA256SUMS
python3 configure.py
cd docker/compose
docker compose --profile '*' config --quiet
trap 'docker compose --profile "*" down -v; rm -rf "$smoke"' EXIT
docker compose up --no-build --pull never -d --wait --wait-timeout 180 gamespy-psp
for attempt in {1..30}; do
    if (echo >/dev/tcp/127.0.0.1/29901) 2>/dev/null; then exit 0; fi
    sleep 1
done
exit 1
