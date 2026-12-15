FROM eclipse-temurin:21-jdk@sha256:c861c938f5ca89b5f2c22ac53d1dc270a1b029bace4fbccb6aa7966d569656d0 AS build
WORKDIR /project
COPY .mvn .mvn
COPY mvnw pom.xml ./
COPY src src
RUN sh ./mvnw -B -DskipTests package

FROM eclipse-temurin:21-jre@sha256:6685f53f44eb3e4878625c6995e05384066e9d400df2eb18fcc7888740492ec7
# Resolve only these installed packages from a dated, Ubuntu-signed security pocket.
RUN --mount=type=tmpfs,target=/var/lib/apt/lists set -eu; \
    echo 'deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://snapshot.ubuntu.com/ubuntu/20261212T000000Z/ resolute-security main' > /tmp/verity.list; \
    packages() { apt-get -o Dir::Etc::sourcelist=/tmp/verity.list -o Dir::Etc::sourceparts=- -o Acquire::Languages=none "$@"; }; \
    packages update --error-on=any; \
    export DEBIAN_FRONTEND=noninteractive; \
    packages -y --only-upgrade --no-remove --no-install-recommends install \
        gcc-16-base=16-20260322-1ubuntu1.1 libgcc-s1=16-20260322-1ubuntu1.1 libstdc++6=16-20260322-1ubuntu1.1 \
        bsdutils=1:2.41.3-3ubuntu2.4 libblkid1=2.41.3-3ubuntu2.4 libc-bin=2.43-2ubuntu2.8 \
        libc-gconv-modules-extra=2.43-2ubuntu2.8 libc6=2.43-2ubuntu2.8 libexpat1=2.7.4-1ubuntu0.5 \
        libmount1=2.41.3-3ubuntu2.4 libnghttp2-14=1.68.0-2ubuntu0.3 libsmartcols1=2.41.3-3ubuntu2.4 \
        libssl3t64=3.5.5-1ubuntu3.8 libuuid1=2.41.3-3ubuntu2.4 libzstd1=1.5.7+dfsg-3ubuntu0.1 \
        locales=2.43-2ubuntu2.8 login=1:4.16.0-2+really2.41.3-3ubuntu2.4 login.defs=1:4.17.4-2ubuntu3.1 \
        mount=2.41.3-3ubuntu2.4 openssl=3.5.5-1ubuntu3.8 openssl-provider-legacy=3.5.5-1ubuntu3.8 \
        passwd=1:4.17.4-2ubuntu3.1 perl-base=5.40.1-7ubuntu0.5 tar=1.35+dfsg-4ubuntu0.5 \
        util-linux=2.41.3-3ubuntu2.4; \
    rm /tmp/verity.list
WORKDIR /app
COPY --from=build /project/target/verity-0.1.0-SNAPSHOT.jar app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
