use serde_json::Value;
use std::sync::LazyLock;

pub static PROFILES: LazyLock<Value> = LazyLock::new(|| {
    serde_json::from_str(include_str!("../mesh.json")).expect("invalid mesh identity registry")
});

pub fn handle(role: &str) -> &'static str {
    PROFILES[role]["handle"].as_str().expect("missing handle")
}

pub fn voice(role: &str) -> &'static str {
    PROFILES[role]["voice"].as_str().expect("missing voice")
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashSet;

    #[test]
    fn every_member_has_a_unique_handle_and_voice() {
        let mut handles = HashSet::new();
        let mut voices = HashSet::new();
        for role in crate::specialists::TEAM.iter().map(|s| s.tool).chain([
            "execution auditor",
            "service oracle",
            "exercise auditor",
            "protocol auditor",
            "grading auditor",
            "run auditor",
        ]) {
            assert!(handles.insert(handle(role)));
            assert!(voices.insert(voice(role)));
        }
        assert_eq!(handles.len(), PROFILES.as_object().unwrap().len());
    }
}
