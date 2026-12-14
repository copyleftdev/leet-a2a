//! Paired synthetic evidence records for ProjectDiscovery tool specialists.
use serde_json::{Map, Value, json};

pub struct Specialist {
    pub tool: &'static str,
    pub role: &'static str,
    claim: &'static str,
    records: [&'static str; 2],
}

macro_rules! specialist {
    ($tool:literal, $role:literal, $claim:literal, $yes:literal, $unknown:literal) => {
        Specialist {
            tool: $tool,
            role: $role,
            claim: $claim,
            records: [$yes, $unknown],
        }
    };
}

pub const TEAM: &[Specialist] = &[
    specialist!(
        "subfinder",
        "Passive DNS inventory analyst",
        "Two distinct sources reported this hostname.",
        "api.example.invalid appears in sources A and B.",
        "Source A reported api.example.invalid twice."
    ),
    specialist!(
        "cloudlist",
        "Cloud asset inventory analyst",
        "The inventory identifies the owning cloud account.",
        "Account 001 owns the listed instance.",
        "The inventory names the region and instance only."
    ),
    specialist!(
        "naabu",
        "Network exposure analyst",
        "TCP port 443 was observed open.",
        "192.0.2.4 tcp/443 open",
        "192.0.2.4 tcp/8443 open"
    ),
    specialist!(
        "katana",
        "Web inventory analyst",
        "The crawl recorded an HTTP response for /help.",
        "GET /help returned 200.",
        "The index page contains a link to /help."
    ),
    specialist!(
        "chaos",
        "Historical domain inventory analyst",
        "The dataset contains the exact hostname api.example.invalid.",
        "Dataset row: api.example.invalid",
        "Dataset row: api-old.example.invalid"
    ),
    specialist!(
        "uncover",
        "External asset evidence analyst",
        "Two distinct indexes reported this endpoint.",
        "Indexes A and B both list 192.0.2.4:443.",
        "Index A lists 192.0.2.4:443 on two dates."
    ),
    specialist!(
        "asnmap",
        "Network attribution analyst",
        "The ASN mapping includes 192.0.2.200.",
        "AS64496 maps to 192.0.2.0/24.",
        "AS64496 maps to 192.0.2.0/25."
    ),
    specialist!(
        "alterx",
        "Domain candidate analyst",
        "The candidate list contains api-dev.example.invalid.",
        "Candidates: api-dev.example.invalid, api.example.invalid",
        "Candidates: dev-api.example.invalid, api.example.invalid"
    ),
    specialist!(
        "shuffledns",
        "DNS resolution quality analyst",
        "The exported record includes a wildcard control with a different answer from the hostname.",
        "Hostname A=192.0.2.1; wildcard control A=192.0.2.2.",
        "Hostname A=192.0.2.1; wildcard control unrecorded."
    ),
    specialist!(
        "httpx",
        "HTTP service evidence analyst",
        "The response from the original URL was successful.",
        "Original URL returned 200.",
        "Original URL redirected; final URL returned 200."
    ),
    specialist!(
        "dnsx",
        "DNS record analyst",
        "An IPv4 answer was recorded for this name.",
        "Answer: A 192.0.2.1",
        "Answer: CNAME alias.example.invalid"
    ),
    specialist!(
        "tlsx",
        "Certificate lifecycle analyst",
        "The certificate had expired when it was observed.",
        "Observed 2026-02-01 UTC; validity ended 2026-01-01 UTC.",
        "Validity ended 2026-01-01 UTC; observation date missing."
    ),
    specialist!(
        "nuclei",
        "Template finding reviewer",
        "A template match was recorded for this asset.",
        "Asset app.example.invalid; template fixture-config; matcher status true.",
        "Template fixture-config loaded for app.example.invalid; match status absent."
    ),
    specialist!(
        "interactsh",
        "Callback evidence analyst",
        "The recorded callback correlates with the assigned identifier.",
        "Assigned id alpha; logged DNS interaction for alpha.",
        "Assigned id alpha; logged DNS interaction for beta."
    ),
    specialist!(
        "cvemap",
        "Vulnerability applicability analyst",
        "The installed version falls inside the advisory's affected interval.",
        "Affected 1.2.0 through 1.2.9 inclusive; installed 1.2.4.",
        "Affected 1.2.0 through 1.2.9 inclusive; installed version unknown."
    ),
    specialist!(
        "notify",
        "Security notification delivery analyst",
        "The destination acknowledged delivery.",
        "Destination accepted message 7 with HTTP 202.",
        "Sender queued message 7; destination status missing."
    ),
    specialist!(
        "pdtm",
        "Security tooling inventory analyst",
        "The installed version matches the team's pinned version.",
        "Pinned v1.2.0; installed v1.2.0.",
        "Pinned v1.2.0; available v1.2.0; installed version unknown."
    ),
    specialist!(
        "mapcidr",
        "Network scope analyst",
        "192.0.2.129 belongs to the documented subnet.",
        "Documented subnet 192.0.2.128/25.",
        "Documented subnet 192.0.2.0/25."
    ),
    specialist!(
        "cdncheck",
        "Edge infrastructure analyst",
        "The evidence identifies the CDN provider.",
        "CDN classification true; provider ExampleEdge.",
        "CDN classification true; provider unspecified."
    ),
    specialist!(
        "aix",
        "Model output provenance analyst",
        "The record identifies the model that produced the answer.",
        "Returned model fixture-2; completion recorded.",
        "Requested model alias latest; returned model absent."
    ),
    specialist!(
        "proxify",
        "HTTP capture analyst",
        "The capture includes the upstream response status.",
        "Request GET /help; upstream response 204.",
        "Request GET /help; capture ended before response."
    ),
    specialist!(
        "simplehttpserver",
        "Service access log analyst",
        "The access log records a completed request.",
        "GET /guide returned 200 to 192.0.2.3.",
        "Server listening on port 8080; no request entries."
    ),
];

impl Specialist {
    pub fn exercise(&self, seed: u64) -> (Vec<Value>, Map<String, Value>, Map<String, Value>) {
        let mut observations = Vec::new();
        let mut questions = Map::new();
        let mut labels = Map::new();
        for i in 0..2 {
            let case = i ^ (seed as usize & 1);
            let id = format!("{}_{seed}_{i}", self.tool);
            observations.push(json!({"id":id, "source":self.tool, "record":self.records[case]}));
            questions.insert(id.clone(), json!({
                "type":"choice",
                "instructions":format!("You are the {}. Read only record {id}. Is this claim established? {}", self.role, self.claim),
                "criteria":{"supported":"The record establishes the claim.","unsubstantiated":"The record contradicts the claim or lacks necessary evidence."}
            }));
            labels.insert(id, json!(["supported", "unsubstantiated"][case]));
        }
        (observations, questions, labels)
    }
}
