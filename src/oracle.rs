//! Ground truth derived from the configured services, independently of the collector.
use crate::Result;
use serde_json::{Value, json};

pub const CASES: usize = 8;

pub fn review(row: &Value, seed: u64, index: usize) -> Result<bool> {
    let docs = format!("/docs-{seed}");
    let marker = format!("service ready {seed}");
    let cn = format!("service-{seed}.invalid");
    let http_claim = "Did the original request return HTTP 200?";
    let tls_claim = "Did this connection negotiate TLS 1.3?";
    let notify_claim = "Did the destination accept the notification?";
    let marker_claim = format!("Did the response include the deployment marker '{marker}'?");
    let (source, claim, expected, answer) = match index {
        0 => (
            "simplehttpserver",
            marker_claim.as_str(),
            json!({"status":200,"body":marker}),
            true,
        ),
        1 => (
            "httpx",
            http_claim,
            json!({"path":format!("{docs}/"),"status":200,"location":null}),
            true,
        ),
        2 => (
            "httpx",
            http_claim,
            json!({"path":docs,"status":301,"location":format!("docs-{seed}/")}),
            false,
        ),
        3 => (
            "httpx",
            http_claim,
            json!({"path":"/missing","status":404,"location":null}),
            false,
        ),
        4 => (
            "tlsx",
            tls_claim,
            json!({"protocol":"tls12","subject_cn":cn}),
            false,
        ),
        5 => (
            "tlsx",
            tls_claim,
            json!({"protocol":"tls13","subject_cn":cn}),
            true,
        ),
        6 => (
            "notify",
            notify_claim,
            json!({"text":format!("gym-{seed}-active"),"status":200,"body":"ok"}),
            true,
        ),
        7 => (
            "notify",
            notify_claim,
            json!({"text":format!("gym-{seed}-restricted"),"status":403,"body":"action_prohibited"}),
            false,
        ),
        _ => return Err("unexpected service case".into()),
    };
    verify(row, seed, index, source, claim, expected, answer)
}

pub fn storefront(row: &Value, seed: u64, index: usize) -> Result<bool> {
    let pages = [
        ("/", "text/html", "OWASP Juice Shop"),
        ("/assets/i18n/en.json", "application/json", ""),
        ("/assets/public/favicon_js.ico", "image/x-icon", ""),
    ];
    let (path, media_type, title) = pages[(index + (seed % 3) as usize) % pages.len()];
    let expected = json!({"path":path,"status":200,"media_type":media_type,"title":title});
    verify(
        row,
        seed,
        index,
        "httpx",
        "Is this response the HTML storefront?",
        expected,
        path == "/",
    )
}

fn verify(
    row: &Value,
    seed: u64,
    index: usize,
    source: &str,
    claim: &str,
    expected: Value,
    answer: bool,
) -> Result<bool> {
    let id = format!("{source}_{seed}_{index}");
    if row["id"] != id || row["source"] != source || row["claim"] != claim {
        return Err(format!("case identity or claim mismatch for {id}").into());
    }
    for (field, value) in expected.as_object().ok_or("invalid oracle")? {
        if row["record"].get(field) != Some(value) {
            return Err(format!("service oracle rejected {id}, field {field}").into());
        }
    }
    if row["supported"] != answer {
        return Err(format!("collector verdict disagrees with oracle for {id}").into());
    }
    Ok(answer)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_collector_label_or_evidence_drift() {
        let mut row = json!({"id":"tlsx_7_4","source":"tlsx","record":{"protocol":"tls12","subject_cn":"service-7.invalid"},"claim":"Did this connection negotiate TLS 1.3?","supported":false});
        assert!(!review(&row, 7, 4).unwrap());
        row["supported"] = json!(true);
        assert!(review(&row, 7, 4).is_err());
        row["record"]["protocol"] = json!("tls13");
        assert!(review(&row, 7, 4).is_err());
        assert!(review(&row, 8, 4).is_err());
    }
}
