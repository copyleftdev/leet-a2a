FROM rust:1.100.1-bookworm@sha256:e8e9a26557403bec5a37ba8b0c3f57ec0992f984ade7dee820071ab418a86b85 AS builder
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

FROM golang:1.27.5-bookworm@sha256:d4287285014a0f2664e06158c254c19ac707abbdc2120e66cf6a5b6b6d29ed8f AS gotoolchain

FROM toolrepo AS toolbuild
COPY --from=gotoolchain /usr/local/go /usr/local/go
ENV PATH="/usr/local/go/bin:${PATH}" GOTOOLCHAIN=local
RUN apt-get update && apt-get install -y --no-install-recommends git gcc libc6-dev libpcap-dev pkg-config && rm -rf /var/lib/apt/lists/*

FROM fixture AS services
COPY services/suite.py /suite.py

FROM coordinator AS recon
COPY services/suite.py services/recon.py /
