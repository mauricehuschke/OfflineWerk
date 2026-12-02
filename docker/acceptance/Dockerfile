# The dependency layer is prepared online. The lifecycle run itself has no network.
ARG DEBIAN_BASE=debian:13-slim
FROM ${DEBIAN_BASE}
LABEL org.offlinewerk.acceptance="package-lifecycle-v1"
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-cryptography python3-gi python3-pil \
    udisks2 pkexec util-linux ca-certificates openssl systemd dbus-user-session \
    dbus-daemon xdg-utils thunar kiwix-tools zim-tools qmapshack routino \
    gdal-bin flatpak ostree gnupg vlc ffmpeg rclone xfce4-terminal \
    && apt-get clean && rm -rf /var/lib/apt/lists/*
WORKDIR /
CMD ["/usr/bin/python3", "-I", "/acceptance/lifecycle.py", "run"]
