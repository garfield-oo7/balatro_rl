//! Piece F, Rust level: `vector::NativeVecEnv` (n envs on a thread pool, DummyVecEnv's autoreset) against n
//! independent `NativeEnv`s stepped one after the other, for n = 1 and 8, run07 and run10, 1, 4 and 8 threads.
//! A fixed action script (legal actions picked by a hash of env, step and phase; a dead-end action now and then),
//! short step caps on some envs so they truncate at different times, seeded resets, unseeded autoresets and a reseed
//! midway. Every step: obs, reward, terminated, truncated, info, the autoreset's obs and info, masks, the table RNG.
//! Game seeds 785601-785699.
#![allow(non_snake_case)]

use balatro_native::env::BaseEnv;
use balatro_native::native::{EnvConfig, NativeEnv};
use balatro_native::nprng::NpRng;
use balatro_native::vector::NativeVecEnv;

fn make(cfg: &EnvConfig, i: usize, cap: u64) -> NativeEnv {
    let prefix = format!("{}{i}", cfg.seed_prefix);
    let c = EnvConfig { seed_prefix: prefix.clone(), max_steps: cap, ..cfg.clone() };
    // a fixed table RNG at construction, so even an unseeded first episode is reproducible
    NativeEnv::with_base(c, BaseEnv::with_rng(&prefix, cap, NpRng::default_rng(9000 + i as u128)))
}

fn pick(mask: &[bool], i: usize, t: usize) -> usize {
    let legal: Vec<usize> = mask.iter().enumerate().filter(|&(_, &m)| m).map(|(a, _)| a).collect();
    let h = (i as u64 + 1).wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ (t as u64).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    if t % 53 == 17 + i || legal.is_empty() {
        return mask.len() - 1; // a dead end unless the table is full
    }
    legal[(h >> 11) as usize % legal.len()]
}

fn run(cfg: EnvConfig, n: usize, threads: usize, steps: usize) -> (usize, usize, usize, usize) {
    // caps differ per env so episodes end at different steps; env 0 keeps the real 600
    let caps: Vec<u64> = (0..n).map(|i| match i { 0 => 600, 1 => 5, 2 => 6, _ => 25 + 13 * i as u64 }).collect();
    let mut solo: Vec<NativeEnv> = (0..n).map(|i| make(&cfg, i, caps[i])).collect();
    let mut vec = NativeVecEnv::new((0..n).map(|i| make(&cfg, i, caps[i])).collect(), threads).unwrap();
    let (mut dones, mut points, mut both, mut cap) = (0, 0, 0, 0);
    for round in 0..2u128 {
        // seeded reset, as VecEnv.seed(s) then reset(): env i gets s + i
        let seeds: Vec<Option<u128>> = (0..n).map(|i| Some(785601 + 40 * round + i as u128)).collect();
        let got = vec.reset(&seeds);
        for (i, g) in got.into_iter().enumerate() {
            let want = solo[i].reset(seeds[i]).unwrap();
            assert_eq!(g.unwrap(), want, "reset round {round} env {i}");
        }
        for t in 0..steps {
            let acts: Vec<usize> = (0..n).map(|i| pick(&solo[i].action_masks(), i, t)).collect();
            let vm = vec.action_masks(&(0..n).collect::<Vec<_>>());
            for i in 0..n {
                assert_eq!(vm[i], solo[i].action_masks(), "mask t {t} env {i}");
            }
            let got = vec.step(&acts);
            for (i, g) in got.into_iter().enumerate() {
                let g = g.unwrap();
                let w = solo[i].step(acts[i]).unwrap();
                assert_eq!(g.step.obs, w.obs, "obs t {t} env {i}");
                assert_eq!(g.step.reward.to_bits(), w.reward.to_bits(), "reward t {t} env {i}");
                assert_eq!((g.step.terminated, g.step.truncated), (w.terminated, w.truncated), "done t {t} env {i}");
                assert_eq!(g.step.info, w.info, "info t {t} env {i}");
                if w.terminated || w.truncated {
                    let r = solo[i].reset(None).unwrap();
                    assert_eq!(g.reset.as_ref(), Some(&r), "autoreset t {t} env {i}");
                    dones += 1;
                    both += usize::from(w.terminated && w.truncated);
                    cap += usize::from(w.truncated && !w.info.iter().any(|(k, _)| k == "run/dead_end"));
                } else {
                    assert!(g.reset.is_none());
                }
                let e = vec.env(i);
                assert_eq!(e.base.np_rng.state(), solo[i].base.np_rng.state(), "rng t {t} env {i}");
                assert_eq!(e.base.game_seed, solo[i].base.game_seed, "game seed t {t} env {i}");
                assert_eq!(e.base.episode_count, solo[i].base.episode_count);
                points += 1;
            }
        }
    }
    (points, dones, both, cap)
}

#[test]
fn F_vector_equals_independent_envs() {
    for (name, cfg) in [("run07", EnvConfig::run07("FVEC")), ("run10", EnvConfig::run10("FVEC"))] {
        for (n, threads) in [(1, 1), (8, 1), (8, 4), (8, 8)] {
            let (points, dones, both, cap) = run(cfg.clone(), n, threads, 150);
            println!("F-vector {name} n={n} threads={threads}: {points} env-steps equal, {dones} autoresets ({cap} truncated by the cap, {both} terminated and truncated together)");
            assert!(dones > 0 || n == 1);
        }
    }
}
