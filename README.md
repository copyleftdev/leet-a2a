# L33T MESH

L33T MESH is a Rust orchestration system for ProjectDiscovery security tools. Its 22 specialist roles use agent-to-agent (A2A) handoffs to connect tool observations, sources and review results in a JSON-LD evidence graph.

The gym is the test harness for the mesh. Its Genesis exercise starts a private OWASP Juice Shop instance and checks the HTTP specialist’s observations against known storefront responses.

## Explore the mesh

Which sources reported a subdomain? The recorded Subfinder run shows eight hostnames, the four providers that reported them, and where their results overlap. A separate httpx exercise traces three local Juice Shop responses through review. [Inspect the Subfinder JSON output](docs/evidence/leet-index-subfinder.json) · [Explore the field manual](docs/index.html)

## What it is for

*Updated 16 December 2026.*

**Use it for** recon on assets you are authorized to test, such as the in-scope assets of a bug bounty program (HackerOne or similar), or your own systems. Observations keep their tool record and a timestamp, so a report can cite what you probed.

**Do not use it for** targets outside a program's published scope or without the owner's permission. It does not exploit anything or prove impact, so a tool match is a lead to verify and not a finding. Read the program policy for rate limits and banned techniques. It is not affiliated with HackerOne or any program.

**Try it.** Copy [examples/recon-scope.json](examples/recon-scope.json), replace it with the in-scope and out-of-scope rules from the program's page, then run `./gym recon my-scope.json`. Every target must match an `in_scope` rule and no `out_of_scope` rule, and a hostname that resolves to a private or excluded address is refused before any probe. It runs httpx and tlsx at a low rate. Port scanning (naabu) is off unless your scope sets `"portscan": true`. The tool checks your scope file, not the program's page, so copy the rules exactly.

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
