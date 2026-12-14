# Publish L33T MESH

Use `main` as the default branch. In **Settings → Pages → Build and deployment**, choose **GitHub Actions**. Restrict the **github-pages** deployment environment to the main branch.

In the main branch ruleset, require pull requests and the **Verify** status check, block force pushes and deletion, and require review by another maintainer when the team has one. In **Code security**, enable secret scanning, push protection, Dependabot alerts and private vulnerability reporting. Use a read-only default workflow token and keep write tokens and secrets disabled for fork pull requests.

The workflow scans Git history, tests Rust and Python, and validates the static site on GitHub-hosted runners. The functional check replays every tool in the pinned catalog and checks its reference-answer audit events. Maintainers can rerun verification from the Actions tab. New commits to a pull request cancel its superseded verification run. Pull requests and manual runs only verify. A successful push to main packages tracked files under `docs/`. A separate job deploys that artifact through the protected Pages environment using its short-lived identity. Review changes to workflows, pins, captured domains, and recordings before merging. Generated local audit and memory stores belong outside Git.

## Security checks and Pages rehearsal

CI runs Clippy with warnings treated as errors and rehearses the Pages archive on pull requests. It archives the committed site, unpacks it, compares it with the working site and validates local asset links in the extracted copy. Main publishes that same archive after verification and the security workflow succeed.

The security workflow runs CodeQL for Rust, Python, JavaScript and Actions, zizmor for workflow configuration, and OSV-Scanner for supported dependency manifests. PR scans check newly introduced dependency findings. Main and weekly scans check the full tree. The custom ProjectDiscovery tool catalog has its own version and digest checks. Configure advanced CodeQL setup for these workflow-driven scans. To enforce CodeQL findings at merge time, enable the code-scanning merge protection rule and select the severity threshold in the repository ruleset. Also require the workflow-security and PR dependency checks.

These checks adapt the security audits and distribution rehearsal from [VEIL’s security workflow](https://github.com/copyleftdev/veil-sdk/blob/main/.github/workflows/security.yml) and [SDK workflow](https://github.com/copyleftdev/veil-sdk/blob/main/.github/workflows/sdk.yml).

## Repository discovery

**About description** — ProjectDiscovery tool orchestration in Rust. Trace Subfinder and httpx observations through A2A specialist handoffs into a JSON-LD evidence graph.

**Website** — Use the URL reported by the first Pages deployment.

**GitHub topics** — `security-orchestration`, `projectdiscovery`, `rust`, `security-automation`, `subfinder`, `subdomain-enumeration`, `a2a`, `evidence-graph`, `json-ld`.

### Keyword research and launch measurement

The December 2026 review used GitHub repository search for ten exact topics, checked topic metadata on all 22 upstream catalog repositories, and sampled web results for tool orchestration, Subfinder output, Rust A2A and SOAR. Repository counts measure the size of a browse category. Search volume, click-through and rankings for this site are unknown before launch.

| Search intent | Priority and destination | Evidence |
| --- | --- | --- |
| ProjectDiscovery tool orchestration | Lead the Pages title, About and README with the ecosystem and the task. Its organization topic is small (40 repositories), so include the name in human-readable copy. | [ProjectDiscovery](https://github.com/projectdiscovery) |
| Subfinder JSON output by source | Strongest concrete example. Land on the recorded run, where a visitor can compare eight hostnames across four providers and inspect the JSON. | [Subfinder output options](https://docs.projectdiscovery.io/opensource/subfinder/usage) |
| Passive subdomain enumeration | Use the upstream task name alongside the example. The subdomain-enumeration topic had 928 repositories and subfinder had 123. | [Subfinder topics](https://github.com/projectdiscovery/subfinder) |
| Security evidence graph / JSON-LD | Describe the downloadable result, especially for developers evaluating integrations. Evidence-graph had 62 repositories, JSON-LD had 1,851 and knowledge-graph had 12,556. | [JSON-LD topic](https://github.com/topics/json-ld) |
| Rust A2A handoffs | Use for architecture discovery. A2A had 2,996 repositories and agent-to-agent had 647. Searches for a Rust SDK already surface the protocol project's implementation. | [A2A Rust SDK](https://github.com/a2aproject/a2a-rs) |
| Security orchestration / security automation | Use as supporting GitHub categories (29 and 2,789 repositories). Broad search results emphasize incident-response playbooks, a different reader intent. | [IBM’s SOAR overview](https://www.ibm.com/think/topics/security-orchestration-automation-response) |

Among the 22 upstream repositories, seven used cli, four used osint and three used reconnaissance. Their popularity alone gives little reason to lead with them. Use Jev and hoa-rs where the page explains their role. Keep Juice Shop attached to the test recording.

After indexing, use Search Console to compare consecutive 28-day windows for the Pages property. Group non-brand queries into ProjectDiscovery orchestration, Subfinder/source attribution, evidence graphs and A2A. Track impressions, clicks and page-level CTR for each group, with branded searches separately. Inspect the actual queries when a group earns impressions but few clicks. Change one title or snippet at a time and log the date. The repository and Pages site are separate search surfaces. [Search Console performance report](https://support.google.com/webmasters/answer/7576553)
