mod mesh;
mod oracle;
mod specialists;

fn audit(reviewer: &str, action: &str, status: &str, detail: Value) {
    eprintln!(
        "{}",
        json!({"gym_audit":1,"reviewer":reviewer,"handle":mesh::handle(reviewer),"action":action,"status":status,"detail":detail})
    );
}
use hoa::a2a::types::wire::A2aObject;
use hoa::core::{ResourceLimits, json::Value as HoaValue};
use hoa::interop::{artifact, envelope};
use hoa::jev::types::{RequestOptions, validate_request, validate_response};
use serde_json::{Map, Value, json};
use std::{env, error::Error, fs, process::ExitCode};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn baseline(seed: u64) -> (Vec<Value>, Map<String, Value>, Map<String, Value>) {
    let mut questions = Map::new();
    let mut labels = Map::new();
    let mut observations = Vec::new();
    let mut order = [0, 1, 2, 3];
    let mut rng = seed;
    for i in (1..order.len()).rev() {
        rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1);
        order.swap(i, ((rng >> 32) % (i as u64 + 1)) as usize);
    }

    for (i, case) in order.into_iter().enumerate() {
        let url = format!("https://service-{seed}-{i}.invalid");
        let (tool, record, label) = match case {
            0 => ("httpx", json!({"url":url,"status_code":503}), "unavailable"),
            1 => ("httpx", json!({"url":url,"status_code":200}), "responded"),
            2 => (
                "nuclei",
                json!({"matched-at":url,"template-id":"fixture-config","info":{"severity":"medium"}}),
                "review",
            ),
            _ => ("httpx", json!({"url":url}), "insufficient"),
        };
        let id = format!("obs_{i}");
        observations.push(json!({"id":id,"source":tool,"record":record}));
        let criteria = json!({"unavailable":"HTTP 503 is recorded","responded":"HTTP 200 is recorded","review":"A named template match needs human review","insufficient":"The record lacks a status or match"});
        questions.insert(id.clone(), json!({"type":"choice","instructions":format!("Classify {id} from its record alone. Use the supplied fields as evidence. A match warrants review and does not establish impact."),"criteria":criteria}));
        labels.insert(id, json!(label));
    }

    (observations, questions, labels)
}

type Exercise = (Vec<Value>, Map<String, Value>, Map<String, Value>);

fn service_exercise(seed: u64, storefront: bool) -> Result<Exercise> {
    let rows: Vec<Value> = serde_json::from_reader(std::io::stdin().lock())?;
    let mut observations = Vec::new();
    let mut questions = Map::new();
    let mut labels = Map::new();
    if rows.len() != if storefront { 3 } else { oracle::CASES } {
        return Err("incomplete or oversized service suite".into());
    }
    for (index, row) in rows.into_iter().enumerate() {
        audit(
            "service oracle",
            "verify observation",
            "start",
            json!({"case":index,"seed":seed}),
        );
        let review = if storefront {
            oracle::storefront
        } else {
            oracle::review
        };
        let supported = review(&row, seed, index)?;
        audit(
            "service oracle",
            "verify observation",
            "pass",
            json!({"id":row["id"]}),
        );
        let id = row["id"].as_str().ok_or("missing case id")?;
        let expert = specialists::TEAM
            .iter()
            .find(|expert| row["source"] == expert.tool)
            .ok_or("unknown service specialist")?;
        let claim = row["claim"].as_str().ok_or("missing claim")?;
        if questions.contains_key(id) {
            return Err("duplicate case id".into());
        }
        observations.push(json!({"id":id,"source":expert.tool,"record":row["record"]}));
        questions.insert(id.into(),json!({"type":"choice","instructions":format!("As the {}, answer from the observed fields in {id}. {claim}",expert.role),"criteria":{"yes":"The evidence establishes the claim.","no":"The evidence does not establish the claim."}}));
        labels.insert(id.into(), json!(if supported { "yes" } else { "no" }));
    }
    if labels.is_empty() {
        return Err("empty service suite".into());
    }
    Ok((observations, questions, labels))
}

fn run() -> Result<bool> {
    let args: Vec<_> = env::args().skip(1).collect();
    if args == ["team"] {
        for expert in specialists::TEAM {
            println!(
                "{}\t{}\t{}\t{}",
                expert.tool,
                mesh::handle(expert.tool),
                expert.role,
                mesh::voice(expert.tool)
            );
        }
        for role in [
            "execution auditor",
            "service oracle",
            "exercise auditor",
            "protocol auditor",
            "grading auditor",
            "run auditor",
        ] {
            println!("{}\t{}\t{}", role, mesh::handle(role), mesh::voice(role));
        }
        return Ok(true);
    }
    let scenario = args.first().map(String::as_str).unwrap_or("");
    let service_mode = matches!(scenario, "services" | "juice-shop");
    let (expert, args) = if args.first().is_some_and(|arg| arg == "specialist") {
        let tool = args
            .get(1)
            .ok_or("specialist needs a tool name; use team to list tools")?;
        let expert = specialists::TEAM
            .iter()
            .find(|expert| {
                expert.tool == tool || mesh::handle(expert.tool).eq_ignore_ascii_case(tool)
            })
            .ok_or("unknown specialist; use team to list tools")?;
        (Some(expert), &args[2..])
    } else if service_mode {
        (None, &args[1..])
    } else {
        (None, &args[..])
    };
    let mode = args.first().map(String::as_str).unwrap_or("replay");
    let seed: u64 = args.get(1).map(String::as_str).unwrap_or("42").parse()?;
    match (mode, args.len()) {
        ("request" | "replay", 0..=2) | ("grade", 3) => {}
        _ => {
            return Err(
                "usage: leet-a2a [replay|request] [SEED] | grade SEED RESPONSE.json".into(),
            );
        }
    }

    audit(
        "exercise auditor",
        "assemble cases",
        "start",
        json!({"seed":seed,"mode":mode}),
    );
    let (observations, mut questions, labels) = match expert {
        Some(expert) => expert.exercise(seed),
        None if service_mode => service_exercise(seed, scenario == "juice-shop")?,
        None => baseline(seed),
    };

    let recall: Option<Value> = env::var("GYM_RECALL")
        .ok()
        .map(|raw| serde_json::from_str(&raw))
        .transpose()?;
    for observation in &observations {
        let id = observation["id"].as_str().ok_or("missing observation id")?;
        let answer = labels
            .get(id)
            .and_then(Value::as_str)
            .ok_or("missing reference answer")?;
        if questions[id]["criteria"].get(answer).is_none() {
            return Err("answer absent from rubric".into());
        }
        let tool = observation["source"]
            .as_str()
            .ok_or("missing tool identity")?;
        let original = questions[id]["instructions"]
            .as_str()
            .ok_or("missing instructions")?;
        let original_question = original.to_owned();
        questions[id]["instructions"] = json!(format!(
            "You are {}. Your working motto is “{}” {original}",
            mesh::handle(tool),
            mesh::voice(tool)
        ));
        if let Some(snapshot) = &recall {
            let mut recalled = Vec::new();
            if let Some(lessons) = snapshot["by_tool"][tool].as_array() {
                let mut instructions = questions[id]["instructions"]
                    .as_str()
                    .ok_or("missing instructions")?
                    .to_owned();
                for lesson in lessons {
                    instructions.push_str("\nReviewed lesson: ");
                    instructions.push_str(lesson["text"].as_str().ok_or("missing lesson text")?);
                    recalled.push(&lesson["id"]);
                }
                questions[id]["instructions"] = json!(instructions);
            }
            audit(
                "exercise auditor",
                "recall reviewed lessons",
                "pass",
                json!({"snapshot":snapshot["id"],"case":id,"tool":tool,"lessons":recalled}),
            );
        }
        audit(
            "exercise auditor",
            "verify rubric",
            "pass",
            json!({"id":id,"tool":observation["source"],"specialist_handle":mesh::handle(tool),"record":observation["record"],"question":original_question,"reference":answer,"origin":if service_mode {"service"} else {"fixture"}}),
        );
    }
    audit(
        "exercise auditor",
        "assemble cases",
        "pass",
        json!({"count":labels.len()}),
    );
    audit(
        "protocol auditor",
        "A2A request handoff",
        "start",
        json!(null),
    );
    let payload = json!({"model":"jev-latest","state":serde_json::to_string(&observations)?,"questions":questions});
    let message = json!({"messageId":format!("gym-{seed}"),"role":"ROLE_USER","parts":[{"mediaType":"application/json","data":{"schema":envelope::REQUEST_SCHEMA,"request_id":format!("eval-{seed}"),"payload":payload}}]});
    let wire = A2aObject::decode(
        "Message",
        &serde_json::to_vec(&message)?,
        ResourceLimits::JEV_REQUEST,
    )
    .map_err(|err| format!("A2A message: {err:?}"))?;
    let HoaValue::Object(object) = wire.document() else {
        return Err("expected message object".into());
    };
    let handoff = envelope::find(object)?.ok_or("missing inference envelope")?;
    let request = validate_request(&handoff.request, RequestOptions::default())?;
    if serde_json::from_slice::<Value>(&handoff.request)? != payload {
        return Err("request changed during handoff".into());
    }
    audit(
        "protocol auditor",
        "A2A request handoff",
        "pass",
        json!({"request_id":handoff.request_id.as_ref()}),
    );
    if mode == "request" {
        println!("{}", std::str::from_utf8(&handoff.request)?);
        return Ok(true);
    }
    audit(
        "protocol auditor",
        "response artifact",
        "start",
        json!({"mode":mode}),
    );
    let body = if mode == "grade" {
        fs::read(&args[2])?
    } else {
        let answers: Map<_, _> = labels
            .iter()
            .map(|(id, label)| {
                let probabilities: Map<_, _> = questions[id]["criteria"].as_object().expect("exercise defines criteria").keys().map(|key| (key.clone(), json!(u8::from(label == key.as_str())))).collect();
                (
                    id.clone(),
                    json!({"type":"choice","choice":label,"confidence":1,"probabilities":probabilities}),
                )
            })
            .collect();
        serde_json::to_vec(
            &json!({"model":"fixture","answers":answers,"usage":{"input_tokens":0,"output_tokens":0}}),
        )?
    };
    let original: Value = serde_json::from_slice(&body)?;
    let response = validate_response(&request, body, 1 << 20)?;
    let carried = artifact::encode(&handoff.request_id, &Ok(response))?;
    let decoded = artifact::decode(&carried)?;
    let response = decoded
        .response(&request, 1 << 20)
        .ok_or("missing response")??;
    let data: Value = serde_json::from_slice(response.raw())?;
    if data != original {
        return Err("response changed during handoff".into());
    }
    audit(
        "protocol auditor",
        "response artifact",
        "pass",
        json!({"model":data["model"]}),
    );
    let mut misses = Vec::new();
    for (id, expected) in &labels {
        let choice = &data["answers"][id]["choice"];
        audit(
            "grading auditor",
            "compare reference answer",
            if choice == expected {
                "pass"
            } else {
                "mismatch"
            },
            json!({"id":id,"expected":expected,"received":choice}),
        );
        if choice != expected {
            misses.push(json!({"id":id,"expected":expected,"received":choice}));
        }
    }
    println!(
        "{}",
        json!({"specialist":expert.map(|entry| entry.tool).unwrap_or(if service_mode {scenario} else {"baseline"}),"seed":seed,"mode":mode,"model":data["model"],"correct":labels.len()-misses.len(),"total":labels.len(),"misses":misses})
    );
    Ok(misses.is_empty())
}

fn main() -> ExitCode {
    match run() {
        Ok(true) => ExitCode::SUCCESS,
        Ok(false) => ExitCode::FAILURE,
        Err(error) => {
            audit(
                "run auditor",
                "evaluation",
                "error",
                json!({"reason":error.to_string()}),
            );
            eprintln!("{error}");
            ExitCode::from(2)
        }
    }
}
