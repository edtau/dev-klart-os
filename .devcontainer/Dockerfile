FROM debian:trixie
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    bash ca-certificates curl git gh gnupg make nano nodejs openssh-client procps python3 python3-aiohttp \
    qemu-system-x86 qemu-utils seabios novnc locales sudo unzip xz-utils \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --shell /bin/bash --uid 1000 vscode \
 && echo 'vscode ALL=(ALL) NOPASSWD:ALL' >/etc/sudoers.d/vscode \
 && chmod 0440 /etc/sudoers.d/vscode
ENV LANG=C.UTF-8
USER vscode
