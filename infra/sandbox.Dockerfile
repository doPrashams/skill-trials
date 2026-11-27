FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl jq git ripgrep python3 python3-yaml \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL https://get.flagsmith.com | sh -s -- --bin-dir /usr/local/bin --no-modify-path

WORKDIR /work
CMD ["sleep", "infinity"]
