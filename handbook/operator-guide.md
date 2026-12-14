# L33T MESH operator guide

## Test the mesh locally

**Get the project.** On the project’s GitHub page, choose **Code → Download ZIP** and extract the whole folder. If someone sent you the project ZIP, start by extracting it. Find the folder containing both `gym` and `README.md`. To see the result before installing anything, open `reports/juice-shop-42/index.html` from the extracted folder in your browser. [GitHub’s ZIP guide](https://docs.github.com/en/repositories/working-with-files/using-files/downloading-source-code-archives)

**Prepare your computer.** Use the instructions for your operating system. The Docker install guides list supported OS versions and hardware requirements.

| Computer | One-time setup | Where to run the gym |
|---|---|---|
| Mac | Choose the Docker Desktop installer for your chip under **Apple menu → About This Mac**. Install Docker Desktop, open it, and wait for the engine to start. [Docker for Mac](https://docs.docker.com/desktop/setup/install/mac-install/) | Open Terminal. Type `cd ` with a trailing space, drag the extracted folder into Terminal, then press Return. The launcher uses the system Bash. |
| Windows | Open PowerShell as administrator, run `wsl --install`, restart and complete Ubuntu’s first-launch setup. Install and start Docker Desktop with the WSL 2 engine. Under **Settings → Resources → WSL Integration**, enable Ubuntu and apply. [Install WSL](https://learn.microsoft.com/en-us/windows/wsl/install) · [Docker for Windows](https://docs.docker.com/desktop/setup/install/windows-install/) · [WSL integration](https://docs.docker.com/desktop/features/wsl/) | Open the extracted project folder in File Explorer. Type `powershell` in the address bar and press Enter. In that window run `wsl -d Ubuntu`. Run the gym commands at the Linux prompt. |
| Linux | Use the Docker Engine instructions for your distribution, including the Buildx plugin. Start the engine and verify your account can run `docker info`. On a minimal Linux installation, install the `bash` package with your distribution’s package manager. [Docker Engine installation](https://docs.docker.com/engine/install/) | Open the extracted folder in your file manager and choose **Open in Terminal**, or use `cd` to enter that folder. |

**Run one command** from that folder:

```sh
bash gym genesis
```

Genesis checks the Docker engine and builder, downloads the gym and app dependencies, and runs the exercise. First use needs internet access and disk space for Docker’s image cache. Python, Rust, Go, the ProjectDiscovery tools and Graphviz run inside containers. The first exercise uses fixture answers and works without a Jev account or API key.

**Check your result.** Look for `"correct":3` and `"total":3`, followed by **First run complete** and an `index.html` path. Open that file in your browser and select **H0PSC0TCH** to see the evidence. Each invocation writes a new report under `reports/genesis-…/`. Later runs reuse the provisioned images.

**If startup stops**, run `bash gym doctor` in the same folder. It identifies a missing Docker CLI, an unreachable engine, an incompatible container platform, or a missing builder. If Bash says it cannot find `gym`, reopen the extracted folder containing `README.md` and `gym`. After resolving the reported issue, rerun `bash gym genesis`.

## Explore the gym

```sh
bash gym team
bash gym services 42
```

The team command lists the specialists and auditors. The services exercise runs eight checks against local HTTP, TLS and webhook services. In the examples below, `bash gym` also works wherever you see `./gym`.

## Shared ProjectDiscovery binary repository

```sh
bash gym tools status
bash gym tools download all
bash gym tools build httpx
bash gym tools status httpx
```

The inventory shows the pinned version, repository status, installation method, executable name and whether a similarly named command exists on your host PATH. Host commands can belong to other projects. The gym uses its verified repository copy. To provision a subset, replace `all` with one or more specialist tool names. Both `download all` and `build all` cover the primary CLI for each of the 22 specialist roles. The CVEMap role uses `vulnx`; the Interactsh role uses `interactsh-client`.

Binaries live under `.gym-tools/linux-amd64/bin/` or `.gym-tools/linux-arm64/bin/`. Set `GYM_TOOL_DIR` to a shared directory accessible to Docker and your team. Give write access to the people who maintain the repository. Team consumers can read the same files; each worker mounts its architecture directory read-only. The binaries target Linux containers, including those running on Docker Desktop. A tool can have additional runtime requirements such as provider credentials or helper programs.

Download verifies the upstream release archive's pinned SHA-256. Build checks out the pinned Git commit inside a Go compiler container and caches build dependencies under `GYM_TOOL_DIR`. Both publish the executable and a receipt with its binary digest. Repeating the same operation reuses a verified binary. A replacement becomes visible atomically, and bulk operations can be retried after a partial failure. Service exercises use either verified installation method and fetch missing commands on demand. Juice Shop needs only httpx. Fixture specialists continue to work without their corresponding binaries.

## Evaluate a model response

```sh
./gym request 42 > request.json
# Submit request.json to Jev through your configured client and save the response.
./gym grade 42 response.json
```

Use the same seed for both commands. The exercise covers HTTP success, service unavailability, a template match requiring human review, and missing evidence. It uses synthetic httpx and Nuclei records. The CLI exits with 0 for a perfect score, 1 for a mismatch, and 2 for an invalid invocation or document.

The A2A handoff runs in process. The four-case suite measures classification on these fixtures. Model accuracy, throughput and inter-agent network latency require separate measurements.

## Tool specialists

The roster covers all 22 tool entries in the [ProjectDiscovery open-source tools index](https://docs.projectdiscovery.io/opensource/index). Each role interprets evidence from its own tool. For example, the TLS analyst compares certificate validity with the observation date, and the callback analyst checks whether an interaction matches the assigned identifier.

```sh
./gym team
./gym specialist tlsx replay 42
./gym specialist tlsx request 42 > tls-request.json
./gym specialist tlsx grade 42 tls-response.json
```

Each exercise pairs two synthetic evidence summaries with the same claim. One substantiates the claim, while the other omits or contradicts a decisive detail. The seed controls presentation order. The exported request carries the rubric, and the grader keeps the expected choices locally. Each specialist uses the same in-process A2A handoff as the baseline. Running a specialist evaluates evidence interpretation without invoking the associated tool.

## Service-backed exercises

Run `./gym services 42`. Docker provisions httpx 1.9.0, simplehttpserver 0.0.6, tlsx 1.2.2 and Notify 1.0.7 from the upstream Linux amd64 or arm64 release archives. Their SHA-256 digests are locked in [the tool catalog](../provisioning/tools.lock.json). The worker receives the recalled lesson text and IDs. Its container uses a read-only filesystem, temporary scratch space and a read-only mount of the shared binary repository.

| Specialists | Running service | Acceptance checks |
|---|---|---|
| simplehttpserver and httpx | ProjectDiscovery file server with a seeded document tree | Exact document bytes, original HTTP 200, directory redirect, missing resource |
| tlsx | Two Python/OpenSSL listeners restricted to TLS 1.2 and TLS 1.3 respectively | Negotiated protocol and seeded certificate subject on both connections |
| notify | Local HTTP receiver implementing two [Slack incoming webhook outcomes](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/) | One matching POST per case, accepted with 200 or rejected with 403 |

Notify uses its custom HTTP provider to exercise the webhook contract. The suite checks the service and tool observations before sending normalized evidence through HOA. The replay score uses fixture answers. Export the request and grade a model response with the same seed:

```sh
./gym services 42 request > service-request.json
./gym services 42 grade service-response.json
```

All clients and listeners share the ephemeral container's loopback interface. Each run creates a fresh certificate, key and temporary working directory. The evidence excludes timestamps, ephemeral ports and key material. Repeating a seed with the same binaries reproduces the evaluation input. The other 18 tool roles currently use evidence fixtures.

## Oracles and audit records

Every `./gym` invocation creates a private JSON Lines journal under `.gym-audit/` and prints its path to stderr. Set `GYM_AUDIT_DIR` to choose a storage directory. The journal survives container cleanup. Read its final invocation event for the exit status. A journal missing that event indicates an interrupted run.

The audit team consists of deterministic software reviewers. The execution auditor records tool invocations, exit codes, service lifecycle events and collected evidence. The service oracle derives the eight expected observations from the seed and scenario specification in Rust, separately from the Python collector. It rejects missing cases, incorrect claims, evidence mismatches and incorrect collector labels before exporting a Jev request. The exercise auditor checks the rubric for each case, the protocol auditor checks the request and response across the HOA handoffs, and the grading auditor records the expected and received choice for every scored answer. The run auditor records the invocation outcome even on a grading mismatch.

The fixture specialists use their authored reference cases. Audit events cover application actions and evaluation boundaries. They are ordinary local files, and the host operator can edit them.

## Combined evidence report

Pass one or more audit journals to the report command. It reads the recorded evidence offline. Use a new output directory for each publication. The report image includes Graphviz. The resulting HTML opens in a browser without a server.

```sh
./gym report .gym-audit/run-EXAMPLE.jsonl .gym-audit/run-SECOND.jsonl --out reports/review
```

Open `index.html` to follow a specialist to its records, reference answers, reviews and journal event numbers. The accompanying `graph.jsonld` defines seven classes and six relationships. It links each observation to its run and specialist, and service-backed records to the configured service. The HTTP client and file server share a service node within their run. Fixture cases remain separate from service observations. A journal digest identifies each invocation, including repeated runs with the same seed. Older journals can lack evidence fields and appear as legacy observations. An interrupted run retains its status and contributes only observations that reached rubric review. Replay grades compare fixture answers with reference answers.

## Mesh memory

The gym imports completed evaluation journals into `.gym-memory/memory.sqlite3` in a transaction after each run. Journal SHA-256 identifies a run. Importing the same bytes twice is idempotent. Interrupted journals stay available on disk. Set `GYM_MEMORY_DB` to use another database.

```sh
./gym memory import .gym-audit/*.jsonl
./gym memory history --tool httpx --seed 42
./gym memory lessons
./gym specialist SP00L request 611
./gym report --seed 42 --out reports/seed-42-memory
```

History and reports retain records, reference answers and review provenance. The prompt path recalls general interpretation rules by tool and evidence type. Four authored rules currently have promotion checks for HTTP redirects, negotiated TLS, receiver acknowledgements and served document content. Promotion requires a successful service run, a matching normalized record and a passing PLUMB0B review of that case. Each lesson keeps its originating run digest and case ID. SP00L and H0PSC0TCH can recall the same HTTP rule. New rule families belong in the curriculum and promotion checks in `scripts/memory.py`.

A specialist (or the service suite or baseline) and seed share one content-addressed snapshot across request, replay and grade. The first invocation pins it, even when it is empty. A fresh seed picks up newly promoted lessons. Set `GYM_SNAPSHOT` to an existing snapshot digest to pin a fresh evaluation to that version. Each question journals its recalled lesson IDs and snapshot digest. The container receives lesson IDs and general rule text. Source records and reference choices stay in host memory storage for this retrieval path.

Back up both the journals and the SQLite database. Use SQLite's online backup API for a consistent database copy during runs. The database stores evaluation pins and historical lesson snapshots in addition to the journal-derived graph. Direct Cargo invocations bypass the host memory coordinator.

## Dogfood run with OWASP Juice Shop

```sh
./gym juice-shop 42
./gym juice-shop 42 request > storefront-request.json
./gym juice-shop 42 grade storefront-response.json
```

Each invocation starts a fresh private Juice Shop 20.5.0 instance from its pinned multi-platform image digest. The httpx worker shares its isolated loopback interface. H0PSC0TCH reads the storefront, the English translation file and the public favicon, in seed-dependent order. PLUMB0B checks each path, HTTP status, media type and title against the pinned application. The check-mode score uses fixture answers. To measure a model, submit the exported request to your client, save its response and run the grade command.

The invocation prints its journal path. Pass that path to `./gym report JOURNAL --out reports/storefront-run` for a report about that invocation. The graph links all three observations to the same Juice Shop service and records the app image digest. The runner publishes no host ports and removes the app container at the end.
