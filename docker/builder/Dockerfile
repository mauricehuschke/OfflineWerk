ARG DEBIAN_IMAGE=debian:trixie-slim
FROM ${DEBIAN_IMAGE}

ARG DEBIAN_IMAGE
ARG BUILD_TARGET=pc-amd64
ENV DEBIAN_FRONTEND=noninteractive \
    LC_ALL=C.UTF-8 \
    PYTHONUNBUFFERED=1 \
    OFFLINEWERK_IMAGE_TARGET=${BUILD_TARGET}

RUN apt-get update \
    && apt-get install --yes --no-install-recommends python3 ca-certificates
COPY scripts/build-distribution.py /opt/offlinewerk-builder/build-distribution.py
COPY docker/builder/install-toolchain.py /opt/offlinewerk-builder/install-toolchain.py
RUN apt-get update \
    && python3 /opt/offlinewerk-builder/install-toolchain.py "${BUILD_TARGET}" "${DEBIAN_IMAGE}" \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

COPY docker/builder/entrypoint.py docker/builder/probe.py /opt/offlinewerk-builder/
RUN mkdir -p /source /work /output /run/lock \
    && chmod 1777 /run/lock

LABEL org.opencontainers.image.title="OfflineWerk distribution builder" \
      org.opencontainers.image.source="https://github.com/mauricehuschke/OfflineWerk" \
      org.opencontainers.image.description="Debian 13 build tools; native target architecture required"
WORKDIR /source
ENTRYPOINT ["/usr/bin/python3", "/opt/offlinewerk-builder/entrypoint.py"]
CMD ["build"]
