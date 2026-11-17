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
