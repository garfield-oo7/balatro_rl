use std::collections::BTreeMap;
use std::fs::File;
use std::io::{BufRead, BufReader};

use balatro_native::engine;
use balatro_native::native::{EnvConfig, NativeEnv, Obs, RewardMode};
use balatro_native::public::ObsVersion;
use balatro_native::types::{ACTIONS_V3, ENTITY_KEYS};
use serde_json::Value;
use sha2::{Digest, Sha256};

fn hash24(bytes: &[u8]) -> String {
    let h = Sha256::digest(bytes);
    let mut s = String::with_capacity(24);
    for b in &h[..12] {
        use std::fmt::Write;
        let _ = write!(s, "{b:02x}");
    }
    s
}

fn hash_f32s(xs: &[f32]) -> String {
    let mut bytes = Vec::with_capacity(xs.len() * 4);
    for &x in xs {
        bytes.extend_from_slice(&x.to_ne_bytes());
    }
    hash24(&bytes)
}

fn hash_bools(xs: &[bool]) -> String {
    let bytes: Vec<u8> = xs.iter().map(|&b| u8::from(b)).collect();
    hash24(&bytes)
}

fn obs_hashes(obs: &Obs) -> BTreeMap<&'static str, String> {
    let mut m = BTreeMap::new();
    m.insert("global", hash_f32s(&obs.base.global));
    for (k, name) in ENTITY_KEYS.iter().enumerate() {
        m.insert(*name, hash_f32s(obs.base.entity(k)));
    }
    m.insert("entity_counts", hash_f32s(&obs.base.entity_counts));
    m.insert("hand_summary", hash_f32s(&obs.hand_summary));
    m.insert("menu", hash_f32s(&obs.menu));
    m.insert("menu_high", hash_f32s(&obs.menu_high));
    m.insert("menu_hidden", hash_f32s(&obs.menu_hidden));
    if let Some(v) = &obs.menu_discard {
        m.insert("menu_discard", hash_f32s(v));
    }
    if let Some(v) = &obs.menu_discard_ratio {
        m.insert("menu_discard_ratio", hash_f32s(v));
    }
    if let Some(v) = &obs.shop_actions {
        m.insert("shop_actions", hash_f32s(v));
    }
    if let Some(sr) = &obs.shop_refs {
        m.insert("shop_base", hash_f32s(&sr.base));
        m.insert("shop_cards", hash_f32s(&sr.cards));
        m.insert("shop_refs", hash_f32s(&sr.refs));
    }
    if let Some(v) = &obs.v3 {
        m.insert("v3", hash_f32s(v));
    }
    if let Some(v) = &obs.hand_refs {
        m.insert("hand_refs", hash_f32s(v));
    }
    m
}

fn cfg_for(ver: &str) -> EnvConfig {
    let (obs_version, actions) = match ver {
        "v1" => (ObsVersion::V1, 640),
        "v2" => (ObsVersion::V2, 640),
        "v3" => (ObsVersion::V3, ACTIONS_V3),
        _ => panic!("unknown version {ver}"),
    };
    EnvConfig {
        seed_prefix: "S0G".into(),
        actions,
        max_steps: 600,
        honest_menu: true,
        discard_menu: true,
        discard_draws: 6,
        shop_actions: true,
        shop_cap: None,
        shop_swaps: false,
        obs_version,
        reward_mode: RewardMode::Legacy,
        shop_visit_cap: None,
        hand_cap: 8,
    }
}

fn main() {
    let path = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "notes/decisions/upstream/jackdaw_130/g2/golden_130.jsonl".into());
    let f = File::open(&path).expect("open golden file");
    let reader = BufReader::new(f);

    let mut cur_ver = String::new();
    let mut env: Option<NativeEnv> = None;
    let mut checked = 0usize;
    let mut resets = 0usize;
    let mut steps = 0usize;
    let mut mismatches = 0usize;

    for (line_no, line) in reader.lines().enumerate() {
        let line = line.unwrap();
        let v: Value = serde_json::from_str(&line).unwrap();
        let Some(tag) = v.get("tag").and_then(Value::as_str) else {
            continue;
        };
        let parts: Vec<&str> = tag.split_whitespace().collect();
        if parts[0] != "nat" {
            continue;
        }
        let ver = parts[1];
        if ver != cur_ver {
            cur_ver = ver.to_owned();
            env = Some(NativeEnv::new(cfg_for(ver)));
        }
        let ne = env.as_mut().unwrap();
        let (obs, r_opt, te, tr) = if parts[3] == "reset" {
            resets += 1;
            let deal: u128 = parts[2].parse().unwrap();
            let (obs, _) = ne.reset(Some(deal)).unwrap();
            (obs, None, false, false)
        } else {
            steps += 1;
            let action: usize = parts[4].parse().unwrap();
            let out = ne.step(action).unwrap();
            (out.obs, Some(out.reward), out.terminated, out.truncated)
        };

        let got_obs = obs_hashes(&obs);
        let want_obs = v["obs"].as_object().unwrap();
        let mut ok = true;
        if got_obs.len() != want_obs.len() {
            eprintln!(
                "line {}: {tag}: obs key count mismatch {} != {}",
                line_no + 1,
                got_obs.len(),
                want_obs.len()
            );
            ok = false;
        }
        for (k, val) in want_obs {
            let want_h = val[2].as_str().unwrap();
            let got_h = got_obs
                .get(k.as_str())
                .map(String::as_str)
                .unwrap_or("<missing>");
            if got_h != want_h {
                eprintln!(
                    "line {}: {tag}: obs[{k}] hash {got_h} != {want_h}",
                    line_no + 1
                );
                ok = false;
            }
        }
        let got_mask = hash_bools(&ne.action_masks().unwrap());
        let want_mask = v["mask"].as_str().unwrap();
        if got_mask != want_mask {
            eprintln!(
                "line {}: {tag}: mask {got_mask} != {want_mask}",
                line_no + 1
            );
            ok = false;
        }
        let got_sh = engine::state_hash(ne.base.game().unwrap());
        let want_sh = v["sh"].as_str().unwrap();
        if got_sh != want_sh {
            eprintln!(
                "line {}: {tag}: state_hash {got_sh} != {want_sh}",
                line_no + 1
            );
            ok = false;
        }
        let want_te = v["te"].as_bool().unwrap();
        let want_tr = v["tr"].as_bool().unwrap();
        if te != want_te || tr != want_tr {
            eprintln!(
                "line {}: {tag}: te/tr ({te},{tr}) != ({want_te},{want_tr})",
                line_no + 1
            );
            ok = false;
        }
        let want_r = v["r"].as_str().map(|s| s.parse::<f64>().unwrap());
        match (r_opt, want_r) {
            (None, None) => {}
            (Some(a), Some(b)) if a.to_bits() == b.to_bits() => {}
            (a, b) => {
                eprintln!("line {}: {tag}: reward {a:?} != {b:?}", line_no + 1);
                ok = false;
            }
        }
        let want_seed = v["seed"].as_str().unwrap();
        if ne.base.game_seed != want_seed {
            eprintln!(
                "line {}: {tag}: seed {} != {want_seed}",
                line_no + 1,
                ne.base.game_seed
            );
            ok = false;
        }
        let want_ep = v["ep"].as_u64().unwrap();
        if ne.base.episode_count != want_ep {
            eprintln!(
                "line {}: {tag}: ep {} != {want_ep}",
                line_no + 1,
                ne.base.episode_count
            );
            ok = false;
        }

        checked += 1;
        if !ok {
            mismatches += 1;
            if mismatches >= 10 {
                break;
            }
        }
    }
    println!(
        "verify_golden: checked={checked} (resets={resets}, steps={steps}) mismatches={mismatches}"
    );
    assert_eq!(mismatches, 0, "golden record mismatches found!");
}
