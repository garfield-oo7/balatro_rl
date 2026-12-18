use std::hint::black_box;
use std::mem::size_of;
use std::time::Instant;

use balatro_native::bounds;
use balatro_native::discard::{self, DiscardsLeftMemo};
use balatro_native::native::{EnvConfig, NativeEnv, Obs, RewardMode};
use balatro_native::public::ObsVersion;
use balatro_native::pyint::PyInt;
use balatro_native::types::ACTIONS_V3;
use jackdaw_core::action::Action;
use jackdaw_core::area::Areas;
use jackdaw_core::card::{Ability, Card};
use jackdaw_core::game::{Game, Runtime};
use jackdaw_core::rng::Rng;
use jackdaw_core::run::RunSpec;
use jackdaw_core::state::{GameState, Phase};
use jackdaw_core::trace::ScoreTrace;
use jackdaw_env::mask::{ActionMask, Legality};
use jackdaw_env::observation::Encoder;
use jackdaw_env::reward::StateSummary;

fn make_v3_cfg() -> EnvConfig {
    EnvConfig {
        seed_prefix: "MICRO".into(),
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
            for (i, e) in table.iter().enumerate() {
                if mask.get(i).copied().unwrap_or(false) && e.action_type == 0 {
                    let v = obs.menu[i];
                    if best_play.is_none_or(|(bv, _)| v > bv) {
                        best_play = Some((v, i));
                    }
                }
            }
            if let Some((_, pi)) = best_play {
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
    for (i, &m) in mask.iter().enumerate() {
        if m && i < table.len() && phase == Phase::BlindSelect && table[i].action_type == 2 {
            return i;
        }
    }
    mask.iter().position(|&m| m).unwrap()
}

fn bench<F: FnMut()>(name: &str, iters: usize, repeats: usize, mut f: F) {
    // Warmup
    for _ in 0..iters.min(50) {
        f();
    }
    let mut samples = Vec::with_capacity(repeats);
    for _ in 0..repeats {
        let t0 = Instant::now();
        for _ in 0..iters {
            f();
        }
        let dt = t0.elapsed();
        samples.push(dt.as_nanos() as f64 / iters as f64);
    }
    samples.sort_by(|a, b| a.total_cmp(b));
    let med = samples[repeats / 2];
    let min = samples[0];
    let max = samples[repeats - 1];
    println!(
        "  {name:<42} {:>9.1} ns/op  [min {:>8.1}, max {:>8.1}]  ({iters}x{repeats})",
        med, min, max
    );
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let repeats: usize = args
        .windows(2)
        .find(|w| w[0] == "--repeats")
        .and_then(|w| w[1].parse().ok())
        .unwrap_or(5);

    println!("=== Struct sizes (bytes) ===");
    println!("  Game:        {}", size_of::<Game>());
    println!("  GameState:   {}", size_of::<GameState>());
    println!("  Runtime:     {}", size_of::<Runtime>());
    println!("  ScoreTrace:  {}", size_of::<ScoreTrace>());
    println!("  Areas:       {}", size_of::<Areas>());
    println!("  Card:        {}", size_of::<Card>());
    println!("  Ability:     {}", size_of::<Ability>());
    println!("  Rng:         {}", size_of::<Rng>());
    println!("  ActionMask:  {}", size_of::<ActionMask>());
    println!("  Encoder:     {}", size_of::<Encoder>());

    // Harvest a realistic mid-game SelectingHand state with jokers/consumables/streams
    let mut env = NativeEnv::new(make_v3_cfg());
    let mut rng_state: u64 = 0xdead_beef_cafe_babe;
    let mut best_hand_game: Option<(Game, usize, f64)> = None;
    let mut best_shop_game: Option<Game> = None;

    for ep in 100_000u128..100_020 {
        let (mut obs, _) = env.reset(Some(ep)).unwrap();
        let mut mask = env.action_masks().unwrap();
        for _ in 0..120 {
            let g = env.base.game().unwrap();
            let nj = g.gs.areas.jokers().len();
            let ante = g.gs.round_resets.ante;
            if g.gs.phase == Phase::SelectingHand
                && g.gs.areas.hand().len() >= 8
                && best_hand_game
                    .as_ref()
                    .is_none_or(|(_, bj, ba)| nj > *bj || (nj == *bj && ante > *ba))
            {
                best_hand_game = Some((g.clone(), nj, ante));
            }
            if g.gs.phase == Phase::Shop && best_shop_game.is_none() && nj >= 2 {
                best_shop_game = Some(g.clone());
            }
            let a = pick_action(&env, &obs, &mask, &mut rng_state);
            let out = env.step(a).unwrap();
            obs = out.obs;
            mask = env.action_masks().unwrap();
            if out.terminated || out.truncated {
                break;
            }
        }
    }

    let (hand_game, nj, ante) = best_hand_game.expect("found SelectingHand state");
    let shop_game = best_shop_game.unwrap_or_else(|| hand_game.clone());
    println!(
        "\n=== Harvested SelectingHand state: ante={ante} jokers={nj} hand={} deck={} rng_streams={} ===",
        hand_game.gs.areas.hand().len(),
        hand_game.gs.areas.deck().len(),
        hand_game.gs.rng.stream_count()
    );

    let play_action = Action::PlayHand(vec![0, 1, 2, 3, 4]);
    let disc_action = Action::Discard(vec![0, 1, 2]);
    let hand_ids: Vec<u32> = hand_game
        .gs
        .areas
        .hand()
        .iter()
        .take(4)
        .chain(hand_game.gs.areas.deck().iter().take(4))
        .map(|c| c.sort_id)
        .collect();

    println!("\n=== Micro-benchmarks (SelectingHand state, repeats={repeats}) ===");
    bench("Game::clone (fresh)", 20_000, repeats, || {
        black_box(hand_game.clone());
    });
    let mut dst = hand_game.clone();
    bench("Game::clone_from (warmed)", 20_000, repeats, || {
        dst.clone_from(&hand_game);
        black_box(&dst);
    });
    bench("clone + step_in_place(PlayHand 5)", 5_000, repeats, || {
        let mut g = hand_game.clone();
        g.step_in_place(&play_action).unwrap();
        black_box(g.gs.sim.last_score);
    });
    let mut scratch = hand_game.clone();
    bench("clone_from + step_in_place(PlayHand 5)", 5_000, repeats, || {
        scratch.clone_from(&hand_game);
        scratch.step_in_place(&play_action).unwrap();
        black_box(scratch.gs.sim.last_score);
    });
    bench("clone + Game::step(PlayHand 5) (tx)", 5_000, repeats, || {
        let mut g = hand_game.clone();
        g.step(&play_action).unwrap();
        black_box(g.gs.sim.last_score);
    });
    bench("clone + step_in_place(Discard 3)", 5_000, repeats, || {
        let mut g = hand_game.clone();
        g.step_in_place(&disc_action).unwrap();
        black_box(&g);
    });
    bench("clone + debug_set_hand(8)", 10_000, repeats, || {
        let mut g = hand_game.clone();
        g.debug_set_hand(&hand_ids).unwrap();
        black_box(&g);
    });
    bench("clone_from + debug_set_hand(8)", 10_000, repeats, || {
        scratch.clone_from(&hand_game);
        scratch.debug_set_hand(&hand_ids).unwrap();
        black_box(&scratch);
    });
    let mut mask = ActionMask::new();
    bench("ActionMask::compute (hand)", 20_000, repeats, || {
        mask.compute(&hand_game, Legality::Vanilla);
        black_box(&mask);
    });
    bench("ActionMask::compute (shop)", 20_000, repeats, || {
        mask.compute(&shop_game, Legality::Vanilla);
        black_box(&mask);
    });
    let mut enc = Encoder::new();
    bench("Encoder::encode (hand)", 20_000, repeats, || {
        let obs = enc.encode(&hand_game.gs);
        black_box(obs.global());
    });
    bench("Encoder::encode (shop)", 20_000, repeats, || {
        let obs = enc.encode(&shop_game.gs);
        black_box(obs.global());
    });
    bench("StateSummary::of", 50_000, repeats, || {
        black_box(StateSummary::of(&hand_game));
    });
    let spec = RunSpec {
        back: jackdaw_core::card::center_by_key("b_red").unwrap(),
        stake: 1,
        seed: "BENCH001".into(),
        challenge: None,
    };
    bench("Game::new_run", 2_000, repeats, || {
        black_box(Game::new_run(&spec).unwrap());
    });
    let snap_val = hand_game.snapshot();
    bench("Game::snapshot()", 1_000, repeats, || {
        black_box(hand_game.snapshot());
    });
    bench("Game::from_snapshot(&val)", 1_000, repeats, || {
        black_box(Game::from_snapshot(&snap_val).unwrap());
    });
    bench("canon::digest(&snap) [isolated]", 1_000, repeats, || {
        black_box(jackdaw_core::canon::digest(&snap_val));
    });
    bench("canon::digest(&hand_game.snapshot())", 1_000, repeats, || {
        black_box(jackdaw_core::canon::digest(&hand_game.snapshot()));
    });

    // End-to-end balatro_native SelectingHand components
    let b = bounds::score_bounds_v2(&hand_game, Phase::SelectingHand).unwrap();
    let n_combos = b.as_ref().map_or(0, |x| x.entries.len());
    println!("\n=== balatro_native SelectingHand components (combos={n_combos}) ===");
    bench("score_bounds_v2 (full)", 200, repeats, || {
        black_box(bounds::score_bounds_v2(&hand_game, Phase::SelectingHand).unwrap());
    });
    mask.compute(&hand_game, Legality::Vanilla);
    let mut nrng = balatro_native::nprng::NpRng::default_rng(42);
    let (table, _) = balatro_native::table::enumerate_v3(
        &hand_game,
        &mask,
        Phase::SelectingHand,
        &mut nrng,
        ACTIONS_V3,
    )
    .unwrap();
    let memo = DiscardsLeftMemo {
        value: Some(PyInt::from(3i64)),
    };
    let mut p = vec![0.0f32; ACTIONS_V3];
    let mut r = vec![0.0f32; ACTIONS_V3];
    let seed = discard::compute_discard_menu_v2(
        &hand_game,
        Phase::SelectingHand,
        b.as_ref(),
        &table,
        6,
        &memo,
        &mut p,
        &mut r,
    )
    .unwrap();
    println!("  discard_menu_v2 ran? {:?}", seed.is_some());
    if seed.is_some() {
        bench("compute_discard_menu_v2 (draws=6)", 20, repeats, || {
            p.fill(0.0);
            r.fill(0.0);
            black_box(
                discard::compute_discard_menu_v2(
                    &hand_game,
                    Phase::SelectingHand,
                    b.as_ref(),
                    &table,
                    6,
                    &memo,
                    &mut p,
                    &mut r,
                )
                .unwrap(),
            );
        });
    }
}
