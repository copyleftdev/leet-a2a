FROM rust:1.99.0-bookworm@sha256:114c7a4425406451c2866b6aafe69fe29b1b298832db1277d411ac73c82d04d6 AS builder
WORKDIR /src
COPY Cargo.toml Cargo.lock mesh.json ./
COPY src ./src
RUN cargo build --release --locked

FROM python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS coordinator
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY mesh.json ./
COPY scripts/*.py ./scripts/

FROM coordinator AS report
RUN apt-get update && apt-get install -y --no-install-recommends graphviz && rm -rf /var/lib/apt/lists/*

FROM coordinator AS fixture
COPY --from=builder /src/target/release/leet-a2a /grader

FROM coordinator AS toolrepo
COPY provisioning/ /catalog/

FROM golang:1.27.4-bookworm@sha256:ce59b41415e2524ae99926fe1f37ce48ba8c194dcbd2a56a65436cdcefa2bd34 AS gotoolchain

FROM toolrepo AS toolbuild
COPY --from=gotoolchain /usr/local/go /usr/local/go
ENV PATH="/usr/local/go/bin:${PATH}" GOTOOLCHAIN=local
RUN apt-get update && apt-get install -y --no-install-recommends git gcc libc6-dev libpcap-dev pkg-config && rm -rf /var/lib/apt/lists/*

FROM fixture AS services
COPY services/suite.py /suite.py
