FROM eclipse-temurin:21-jre@sha256:6685f53f44eb3e4878625c6995e05384066e9d400df2eb18fcc7888740492ec7 AS trust
FROM postgres:18.7@sha256:64c8b0d31e4ab6ea665e8426ea406a94bf52de3c05b3a4a8bf713704eefa9328

# Use only the signed security suite. Fail closed if a pinned revision disappears.
RUN --mount=type=bind,from=trust,source=/etc/ssl/certs/ca-certificates.crt,target=/tmp/approved-ca.crt,readonly \
    --mount=type=tmpfs,target=/var/lib/apt/lists \
    set -eu; \
    echo 'deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://deb.debian.org/debian-security trixie-security main' > /tmp/verity.list; \
    packages() { apt-get -o Acquire::https::CaInfo=/tmp/approved-ca.crt -o Dir::Etc::sourcelist=/tmp/verity.list -o Dir::Etc::sourceparts=- -o Acquire::Languages=none "$@"; }; \
    packages update --error-on=any; \
    sha256sum /var/lib/apt/lists/*InRelease; \
    export DEBIAN_FRONTEND=noninteractive; \
    packages -y --only-upgrade --no-remove --no-install-recommends install \
        libc6=2.41-12+deb13u6 \
        libc-bin=2.41-12+deb13u6 \
        login.defs=1:4.17.5-0+deb13u1 \
        passwd=1:4.17.5-0+deb13u1 \
        openssl-provider-legacy=3.5.10-1~deb13u1 \
        libzstd1=1.5.7+dfsg-1+deb13u1 \
        libssl3t64=3.5.10-1~deb13u1 \
        libc-l10n=2.41-12+deb13u6 \
        locales=2.41-12+deb13u6 \
        openssl=3.5.10-1~deb13u1 \
        zstd=1.5.7+dfsg-1+deb13u1; \
    rm /tmp/verity.list; \
    postgres --version
