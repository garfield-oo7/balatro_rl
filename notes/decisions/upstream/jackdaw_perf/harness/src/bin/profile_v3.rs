use std::hash::{DefaultHasher, Hash, Hasher};
use std::hint::black_box;
use std::time::Instant;

use balatro_native::native::{EnvConfig, NativeEnv, Obs, RewardMode};
use balatro_native::public::ObsVersion;
use balatro_native::types::ACTIONS_V3;
use jackdaw_core::state::Phase;

fn make_v3_cfg() -> EnvConfig {
    EnvConfig {
        seed_prefix: "PERF_V3".into(),
        actions: ACTIONS_V3,
        max_steps: 600,
        honest_menu: true,
        discard_menu: true,
        discard_draws: 6,
        shop_actions: true,
        shop_cap: None,
        shop_swaps: false,
        obs_version: ObsVersion::V3,
        reward_mode: RewardMode::V3,
        shop_visit_cap: Some(20),
        hand_cap: 32,
    }
}

/// Deterministic heuristic policy that plays strong hands, discards when weak, buys jokers/packs in shop,
/// so episodes progress through multiple antes with jokers, consumables, enhanced cards, and bosses.
fn pick_action(env: &NativeEnv, obs: &Obs, mask: &[bool], rng: &mut u64) -> usize {
    let mut next_u64 = || {
        *rng ^= *rng << 13;
        *rng ^= *rng >> 7;
        *rng ^= *rng << 17;
        *rng
    };
    let table = env.table_tuples();
    let phase = env.base.phase().unwrap();

    match phase {
        Phase::SelectingHand => {
            let mut best_play: Option<(f32, usize)> = None;
            let mut best_disc: Option<(f32, usize)> = None;
            let md = obs.menu_discard.as_deref();
            for (i, e) in table.iter().enumerate() {
                if !mask.get(i).copied().unwrap_or(false) {
                    continue;
                }
                if e.action_type == 0 {
                    let v = obs.menu[i];
                    if best_play.is_none_or(|(bv, _)| v > bv) {
                        best_play = Some((v, i));
                    }
                } else if e.action_type == 1 {
                    if let Some(m) = md {
                        let v = m[i];
                        if best_disc.is_none_or(|(bv, _)| v > bv) {
                            best_disc = Some((v, i));
                        }
                    }
                }
            }
            if let Some((pv, pi)) = best_play {
                if pv < 1.0 {
                    if let Some((dv, di)) = best_disc {
                        if dv > 0.25 {
                            return di;
                        }
                    }
                }
                return pi;
            }
        }
        Phase::Shop => {
            let mut buys = Vec::new();
            let mut exit = None;
            for (i, e) in table.iter().enumerate() {
                if !mask.get(i).copied().unwrap_or(false) {
                    continue;
                }
                match e.action_type {
                    8 | 10 | 12 | 22 => buys.push(i),
                    5 => exit = Some(i),
                    _ => {}
                }
            }
            if !buys.is_empty() && (next_u64() % 3 != 0) {
                return buys[(next_u64() as usize) % buys.len()];
            }
            if let Some(x) = exit {
                return x;
            }
        }
        _ => {}
    }

    let mut legal = Vec::new();
    for (i, &m) in mask.iter().enumerate() {
        if m && i < table.len() {
            if phase == Phase::BlindSelect && table[i].action_type == 2 {
                return i;
            }
            legal.push(i);
        }
    }
    legal[(next_u64() as usize) % legal.len()]
}

fn hash_f32_slice(h: &mut DefaultHasher, s: &[f32]) {
    for &x in s {
        x.to_bits().hash(h);
    }
}

fn run_once(total_steps: usize, verify: bool) -> (f64, u64, usize, u64, f64, [usize; 6], usize) {
    let cfg = make_v3_cfg();
    cfg.check().unwrap();
    let mut env = NativeEnv::new(cfg);

    let mut rng_state: u64 = 0x1234_5678_9abc_def0;
    let mut ep: u128 = 100_000;
    let (mut obs, _) = env.reset(Some(ep)).unwrap();
    let mut mask = env.action_masks().unwrap();

    let mut phase_counts = [0usize; 6];
    let mut obs_shop_snapshots = 0usize;
    let mut episodes = 0usize;
    let mut max_ante = 1.0f64;
    let mut total_blinds = 0u64;
    let mut hasher = DefaultHasher::new();

    let t0 = Instant::now();
    for step in 0..total_steps {
        let p = env.base.phase().unwrap();
        phase_counts[p as usize] += 1;

        let a = pick_action(&env, &obs, &mask, &mut rng_state);
        let out = env.step(a).unwrap();
        obs = out.obs;
        mask = env.action_masks().unwrap();

        let post_p = env.base.phase().unwrap();
        if matches!(post_p, Phase::Shop | Phase::PackOpening) {
            obs_shop_snapshots += 1;
        }

        if verify {
            out.reward.to_bits().hash(&mut hasher);
            out.terminated.hash(&mut hasher);
            out.truncated.hash(&mut hasher);
            hash_f32_slice(&mut hasher, &obs.base.global);
            hash_f32_slice(&mut hasher, &obs.hand_summary);
            hash_f32_slice(&mut hasher, &obs.menu);
            if let Some(md) = &obs.menu_discard {
                hash_f32_slice(&mut hasher, md);
            }
            if let Some(v3) = &obs.v3 {
                hash_f32_slice(&mut hasher, v3);
            }
            mask.hash(&mut hasher);
            if step % 20 == 0 {
                let g = env.base.game().unwrap();
                balatro_native::engine::state_hash(g).hash(&mut hasher);
            }
        } else {
            out.reward.to_bits().hash(&mut hasher);
        }

        if out.terminated || out.truncated {
            episodes += 1;
            if env.base.ep_max_ante > max_ante {
                max_ante = env.base.ep_max_ante;
            }
            total_blinds += env.base.ep_blinds;
            ep += 1;
            let (o, _) = env.reset(Some(ep)).unwrap();
            obs = o;
            mask = env.action_masks().unwrap();
        }
    }
    let dt = t0.elapsed();
    let checksum = black_box(hasher.finish());
    (
        total_steps as f64 / dt.as_secs_f64(),
        checksum,
        episodes,
        total_blinds,
        max_ante,
        phase_counts,
        obs_shop_snapshots,
    )
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let total_steps: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(10_000);
    let verify = args.iter().any(|a| a == "--verify");
    let repeats: usize = args
        .windows(2)
        .find(|w| w[0] == "--repeats")
        .and_then(|w| w[1].parse().ok())
        .unwrap_or(5);

    // 1 short warmup run (200 steps) to warm caches/allocator.
    let _ = run_once(total_steps.min(200), verify);

    let mut rates = Vec::with_capacity(repeats);
    let mut ref_checksum = None;
    let mut last_meta = None;
    for _ in 0..repeats {
        let (rate, ck, episodes, blinds, max_ante, phases, snap_steps) =
            run_once(total_steps, verify);
        if let Some(prev) = ref_checksum {
            assert_eq!(prev, ck, "non-deterministic checksum across repeats");
        } else {
            ref_checksum = Some(ck);
        }
        rates.push(rate);
        last_meta = Some((episodes, blinds, max_ante, phases, snap_steps));
    }
    rates.sort_by(|a, b| a.total_cmp(b));
    let med = rates[repeats / 2];
    let min = rates[0];
    let max = rates[repeats - 1];
    let (episodes, blinds, max_ante, phases, snap_steps) = last_meta.unwrap();

    println!(
        "profile_v3: steps={} repeats={} median={:.1} steps/s [min {:.1}, max {:.1}] episodes={} blinds={} max_ante={:.0} checksum={:016x}",
        total_steps,
        repeats,
        med,
        min,
        max,
        episodes,
        blinds,
        max_ante,
        ref_checksum.unwrap()
    );
    println!(
        "  pre-step phases: BlindSelect={} SelectingHand={} RoundEval={} Shop={} PackOpening={} GameOver={} | post-step Shop/PackOpening obs snapshots={} ({:.1}%)",
        phases[0],
        phases[1],
        phases[2],
        phases[3],
        phases[4],
        phases[5],
        snap_steps,
        100.0 * snap_steps as f64 / total_steps as f64
    );
}
