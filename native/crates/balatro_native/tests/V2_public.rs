//! shop09 obs v2 on the native route, Rust side: S9 (the table RNG at every v2 reset is `default_rng(S9_SEED)`,
//! seeded, unseeded and vector autoreset alike; v1 keeps the deal seed and the running RNG), and natural v2 games that
//! run end to end with every array finite and in range. Parity with the Python route is tests/test_shop09_native.py.

use balatro_native::native::{EnvConfig, NativeEnv};
use balatro_native::nprng::NpRng;
use balatro_native::public::{ObsVersion, S9_SEED};
use balatro_native::vector::NativeVecEnv;

fn v2(prefix: &str) -> EnvConfig {
    EnvConfig { obs_version: ObsVersion::V2, ..EnvConfig::shop03(prefix) }
}

fn s9() -> balatro_native::nprng::NpRngState {
    NpRng::default_rng(S9_SEED).state()
}

#[test]
fn s9_at_every_reset() {
    let mut e = NativeEnv::new(v2("S9T"));
    e.base.np_rng = NpRng::default_rng(77);
    e.reset(Some(909_801)).unwrap();
    assert_eq!(e.base.np_rng.state(), s9(), "seeded reset");
    e.base.np_rng = NpRng::default_rng(78);
    e.reset(None).unwrap();
    assert_eq!(e.base.np_rng.state(), s9(), "unseeded reset");
    assert_eq!(e.base.game_seed, "S9T_1", "the game seed logic is unchanged");
    // v1: the deal seed (seeded) and the running generator (unseeded)
    let mut e = NativeEnv::new(EnvConfig::shop03("S9T"));
    e.reset(Some(909_801)).unwrap();
    assert_eq!(e.base.np_rng.state(), NpRng::default_rng(909_801).state());
    e.base.np_rng = NpRng::default_rng(78);
    e.reset(None).unwrap();
    assert_eq!(e.base.np_rng.state(), NpRng::default_rng(78).state());
}

#[test]
fn s9_at_vector_autoreset() {
    let envs: Vec<NativeEnv> = (0..2)
        .map(|i| {
            let mut c = v2(&format!("S9V{i}"));
            c.max_steps = 4;
            let mut e = NativeEnv::new(c);
            e.base.np_rng = NpRng::default_rng(100 + i as u128);
            e
        })
        .collect();
    let mut v = NativeVecEnv::new(envs, 1).unwrap();
    for r in v.reset(&[Some(909_802), None]) {
        r.unwrap();
    }
    let mut autoresets = 0;
    for _ in 0..12 {
        let acts: Vec<usize> = (0..2)
            .map(|i| v.env(i).action_masks().unwrap().iter().position(|&m| m).unwrap_or(0))
            .collect();
        for (i, s) in v.step(&acts).into_iter().enumerate() {
            let s = s.unwrap();
            if s.done() {
                autoresets += 1;
                assert_eq!(v.env(i).base.np_rng.state(), s9(), "autoreset of env {i}");
            }
        }
    }
    assert!(autoresets >= 2, "{autoresets}");
}

#[test]
fn v2_natural_games_run() {
    let mut steps = 0usize;
    for (k, deal) in (909_810u128..909_814).enumerate() {
        let mut e = NativeEnv::new(v2("S9N"));
        let (obs, _) = e.reset(Some(deal)).unwrap();
        let mut obs = obs;
        let mut rng = NpRng::default_rng(deal + k as u128);
        for _ in 0..600 {
            assert!(obs.hand_summary.iter().all(|x| x.is_finite() && *x <= 3.0));
            assert!(obs.base.hand_card.chunks(15).all(|r| r[11] == 0.0), "times_played zeroed");
            let m = e.action_masks().unwrap();
            let legal: Vec<usize> = (0..m.len()).filter(|&i| m[i]).collect();
            let a = if legal.is_empty() { e.table.len() } else { legal[rng.integers(legal.len() as u64) as usize] };
            let s = e.step(a).unwrap();
            steps += 1;
            obs = s.obs;
            if s.terminated || s.truncated {
                break;
            }
        }
    }
    assert!(steps > 20, "{steps}"); // random play loses the first blinds in about ten steps
}

fn v3_noao() -> EnvConfig {
    EnvConfig {
        seed_prefix: "EVAL".into(),
        actions: 2304,
        max_steps: 600,
        honest_menu: true,
        discard_menu: true,
        discard_draws: 6,
        shop_actions: true,
        shop_cap: None,
        shop_swaps: false,
        obs_version: ObsVersion::V3,
        reward_mode: balatro_native::native::RewardMode::V3,
        shop_visit_cap: Some(30),
        hand_cap: 8,
        joker_moves: false,
        tarot_steps: false,
        hand_moves: false,
    }
}

/// Regression test for Astra review Blocker #1: a mid-encoding error inside `shop_refs_v3_into`
/// must leave full buffers marked dirty so subsequent resets/steps return zeroed shop keys.
#[test]
fn failed_shop_encode_leaves_no_stale_obs_after_reset() {
    let mut e = NativeEnv::new(v3_noao());
    let (fresh_obs, _) = e.reset(Some(1)).unwrap();
    e.step(0).unwrap(); // SelectBlind -> SelectingHand
    let mut snap: serde_json::Value = serde_json::from_str(&balatro_native::engine::snapshot_text(e.base.game().unwrap())).unwrap();
    snap["blind"]["chips"] = serde_json::json!(1);
    e.inject_snapshot(&snap.to_string()).unwrap();
    e.step(0).unwrap(); // PlayHand -> wins blind -> RoundEval
    e.step(0).unwrap(); // CashOut -> Shop
    let mut shop_snap: serde_json::Value =
        serde_json::from_str(&balatro_native::engine::snapshot_text(e.base.game().unwrap())).unwrap();
    // Corrupt shop_jokers[1]: perishable=true with perish_tally=null triggers UnsupportedError mid-encoding.
    shop_snap["areas"]["shop_jokers"][1]["stickers"]["perishable"] = serde_json::json!(true);
    shop_snap["areas"]["shop_jokers"][1]["stickers"]["perish_tally"] = serde_json::Value::Null;
    let err = e.inject_snapshot(&shop_snap.to_string()).unwrap_err();
    assert!(matches!(err, balatro_native::types::ObsError::Unsupported(_)), "got {err:?}");

    let (after_reset, _) = e.reset(Some(1)).unwrap();
    assert_eq!(after_reset, fresh_obs, "reset after failed shop encode must match fresh reset bit-for-bit");
    let (after_reset2, _) = e.reset(Some(1)).unwrap();
    assert_eq!(after_reset2, fresh_obs, "second reset after failed shop encode must match fresh reset bit-for-bit");
}

/// Regression test for Astra review Blocker #2: a `forced_selection` card in the deck must not
/// lose its flag during scoring undo or bypass Bell validation in the cached discard scorer.
#[test]
fn forced_selection_in_deck_enforces_bell_validation_in_discard_menu() {
    let mut e1 = NativeEnv::new(v3_noao());
    e1.reset(Some(1)).unwrap();
    e1.step(0).unwrap();
    let mut snap: serde_json::Value = serde_json::from_str(&balatro_native::engine::snapshot_text(e1.base.game().unwrap())).unwrap();
    snap["blind"]["key"] = serde_json::json!("bl_flint");
    snap["blind"]["boss"] = serde_json::json!(true);
    snap["areas"]["deck"][0]["ability"]["forced_selection"] = serde_json::json!(true);

    // Reference env with an unused modifier forcing the un-optimized validated path.
    let mut e2 = NativeEnv::new(v3_noao());
    e2.reset(Some(1)).unwrap();
    e2.step(0).unwrap();
    let mut snap2 = snap.clone();
    snap2["modifiers"] = serde_json::json!({"review_noop": true});

    let r1 = e1.inject_snapshot(&snap.to_string());
    let r2 = e2.inject_snapshot(&snap2.to_string());
    assert!(
        matches!(&r1, Err(balatro_native::types::ObsError::Illegal(m)) if m.contains("forced")),
        "expected forced-card IllegalActionError on turbo path, got {r1:?}"
    );
    assert!(
        matches!(&r2, Err(balatro_native::types::ObsError::Illegal(m)) if m.contains("forced")),
        "expected forced-card IllegalActionError on reference path, got {r2:?}"
    );
}
