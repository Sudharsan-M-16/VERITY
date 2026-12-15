FROM grafana/grafana:12.4.17-ubuntu@sha256:7900d0d0177943236ecea4929428ef2aa8837a26a61bde5680c17957491e3f75
USER 0
# Resolve only these installed packages from a dated, Ubuntu-signed security pocket.
RUN --mount=type=tmpfs,target=/var/lib/apt/lists set -eu; \
    echo 'deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://snapshot.ubuntu.com/ubuntu/20261212T000000Z/ noble-security main' > /tmp/verity.list; \
    packages() { apt-get -o Dir::Etc::sourcelist=/tmp/verity.list -o Dir::Etc::sourceparts=- -o Acquire::Languages=none "$@"; }; \
    packages update --error-on=any; \
    export DEBIAN_FRONTEND=noninteractive; \
    packages -y --only-upgrade --no-remove --no-install-recommends install \
        gcc-14-base=14.2.0-4ubuntu2~24.04.2 libgcc-s1=14.2.0-4ubuntu2~24.04.2 libstdc++6=14.2.0-4ubuntu2~24.04.2 \
        bsdutils=1:2.39.3-9ubuntu6.7 \
        libblkid1=2.39.3-9ubuntu6.7 \
        libc-bin=2.39-0ubuntu8.13 \
        libc6=2.39-0ubuntu8.13 \
        libmount1=2.39.3-9ubuntu6.7 \
        libsmartcols1=2.39.3-9ubuntu6.7 \
        libuuid1=2.39.3-9ubuntu6.7 \
        libzstd1=1.5.5+dfsg2-2ubuntu0.1 \
        mount=2.39.3-9ubuntu6.7 \
        tar=1.35+dfsg-3ubuntu0.5 \
        util-linux=2.39.3-9ubuntu6.7; \
    rm /tmp/verity.list
USER 472
