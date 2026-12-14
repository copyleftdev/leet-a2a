# L33T MESH

L33T MESH is a Rust orchestration system for ProjectDiscovery security tools. Its 22 specialist roles use agent-to-agent (A2A) handoffs to connect tool observations, sources and review results in a JSON-LD evidence graph.

The gym is the test harness for the mesh. Its Genesis exercise starts a private OWASP Juice Shop instance and checks the HTTP specialist’s observations against known storefront responses.

## Explore the mesh

Which sources reported a subdomain? The recorded Subfinder run shows eight hostnames, the four providers that reported them, and where their results overlap. A separate httpx exercise traces three local Juice Shop responses through review. [Inspect the Subfinder JSON output](docs/evidence/leet-index-subfinder.json) · [Explore the field manual](docs/index.html)

## Run the first integration test

With Docker running Linux containers, open Bash in the project folder and run:

```sh
bash gym genesis
```

Genesis provisions the tools, runs the private test, and prints the path to its HTML report. For installation from zero, custom tool provisioning, model evaluation, audit records, and memory, see the [operator guide](handbook/operator-guide.md).

## Project information

- [Upstream projects and recording credits](docs/credits.html)
- [CI, repository settings and Pages deployment](.github/publication.md)
- [Rust dependency lockfile](Cargo.lock) and [ProjectDiscovery tool catalog](provisioning/tools.lock.json)
