use std::alloc::{GlobalAlloc, Layout, System};
use std::hint::black_box;
use std::sync::atomic::{AtomicUsize, Ordering};

use jackdaw_core::action::Action;
use jackdaw_core::game::Game;
use jackdaw_core::run::RunSpec;
use jackdaw_env::mask::{ActionMask, Legality};
use jackdaw_env::observation::Encoder;
use jackdaw_env::reward::StateSummary;

struct CountingAlloc;

static ALLOC_COUNT: AtomicUsize = AtomicUsize::new(0);
static ALLOC_BYTES: AtomicUsize = AtomicUsize::new(0);

unsafe impl GlobalAlloc for CountingAlloc {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        ALLOC_COUNT.fetch_add(1, Ordering::Relaxed);
        ALLOC_BYTES.fetch_add(layout.size(), Ordering::Relaxed);
        unsafe { System.alloc(layout) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
        ALLOC_COUNT.fetch_add(1, Ordering::Relaxed);
        ALLOC_BYTES.fetch_add(new_size, Ordering::Relaxed);
        unsafe { System.realloc(ptr, layout, new_size) }
    }
}

#[global_allocator]
static GLOBAL: CountingAlloc = CountingAlloc;

fn measure_alloc<F: FnMut()>(name: &str, iters: usize, mut f: F) {
    // Warmup so destination buffers are at steady-state capacity.
    f();
    let c0 = ALLOC_COUNT.load(Ordering::Relaxed);
    let b0 = ALLOC_BYTES.load(Ordering::Relaxed);
    for _ in 0..iters {
        f();
    }
    let dc = ALLOC_COUNT.load(Ordering::Relaxed) - c0;
    let db = ALLOC_BYTES.load(Ordering::Relaxed) - b0;
    println!(
        "  {name:<42} {:>7.1} allocs/op  {:>9.1} bytes/op",
        dc as f64 / iters as f64,
        db as f64 / iters as f64
    );
}

/// Counts allocations strictly inside `op`, excluding `setup`.
fn measure_alloc_isolated<T, S: FnMut(&mut T), F: FnMut(&mut T)>(
    name: &str,
    iters: usize,
    state: &mut T,
    mut setup: S,
    mut op: F,
) {
    // Warmup
    setup(state);
    op(state);
    let mut dc = 0usize;
    let mut db = 0usize;
    for _ in 0..iters {
        setup(state);
        let c0 = ALLOC_COUNT.load(Ordering::Relaxed);
        let b0 = ALLOC_BYTES.load(Ordering::Relaxed);
        op(state);
        dc += ALLOC_COUNT.load(Ordering::Relaxed) - c0;
        db += ALLOC_BYTES.load(Ordering::Relaxed) - b0;
    }
    println!(
        "  {name:<42} {:>7.1} allocs/op  {:>9.1} bytes/op",
        dc as f64 / iters as f64,
        db as f64 / iters as f64
    );
}

fn main() {
    let spec = RunSpec {
        back: jackdaw_core::card::center_by_key("b_red").unwrap(),
        stake: 1,
        seed: "ALLOC01".into(),
        challenge: None,
    };
    let mut game = Game::new_run(&spec).unwrap();
    game.step(&Action::SelectBlind).unwrap();
    let play_action = Action::PlayHand(vec![0, 1, 2, 3, 4]);
    let disc_action = Action::Discard(vec![0, 1, 2]);
    let hand_ids: Vec<u32> = game
        .gs
        .areas
        .hand()
        .iter()
        .take(4)
        .chain(game.gs.areas.deck().iter().take(4))
        .map(|c| c.sort_id)
        .collect();

    println!("=== Heap allocations per op (early SelectingHand, ALLOC01, 0 jokers, no Lucky cards) ===");
    measure_alloc("Game::clone (fresh)", 1000, || {
        black_box(game.clone());
    });
    let mut dst = game.clone();
    measure_alloc("Game::clone_from (warmed)", 1000, || {
        dst.clone_from(&game);
        black_box(&dst);
    });
    let mut scratch = game.clone();
    measure_alloc_isolated(
        "step_in_place(PlayHand 5) [isolated]",
        1000,
        &mut scratch,
        |s| s.clone_from(&game),
        |s| {
            s.step_in_place(&play_action).unwrap();
            black_box(s.gs.sim.last_score);
        },
    );
    measure_alloc("clone_from + step_in_place(PlayHand 5)", 1000, || {
        scratch.clone_from(&game);
        scratch.step_in_place(&play_action).unwrap();
        black_box(scratch.gs.sim.last_score);
    });
    measure_alloc("clone + step_in_place(PlayHand 5)", 1000, || {
        let mut g = game.clone();
        g.step_in_place(&play_action).unwrap();
        black_box(g.gs.sim.last_score);
    });
    measure_alloc_isolated(
        "step_in_place(Discard 3) [isolated]",
        1000,
        &mut scratch,
        |s| s.clone_from(&game),
        |s| {
            s.step_in_place(&disc_action).unwrap();
            black_box(s);
        },
    );
    measure_alloc_isolated(
        "debug_set_hand(8) [isolated]",
        1000,
        &mut scratch,
        |s| s.clone_from(&game),
        |s| {
            s.debug_set_hand(&hand_ids).unwrap();
            black_box(s);
        },
    );
    measure_alloc("clone_from + debug_set_hand(8)", 1000, || {
        scratch.clone_from(&game);
        scratch.debug_set_hand(&hand_ids).unwrap();
        black_box(&scratch);
    });
    measure_alloc("clone + debug_set_hand(8)", 1000, || {
        let mut g = game.clone();
        g.debug_set_hand(&hand_ids).unwrap();
        black_box(&g);
    });
    let mut mask = ActionMask::new();
    measure_alloc("ActionMask::compute", 1000, || {
        mask.compute(&game, Legality::Vanilla);
        black_box(&mask);
    });
    let mut enc = Encoder::new();
    measure_alloc("Encoder::encode", 1000, || {
        let obs = enc.encode(&game.gs);
        black_box(obs.global());
    });
    measure_alloc("StateSummary::of", 1000, || {
        black_box(StateSummary::of(&game));
    });
    measure_alloc("Game::new_run", 200, || {
        black_box(Game::new_run(&spec).unwrap());
    });
    let snap = game.snapshot();
    measure_alloc("Game::snapshot()", 200, || {
        black_box(game.snapshot());
    });
    measure_alloc("Game::from_snapshot(&val)", 200, || {
        black_box(Game::from_snapshot(&snap).unwrap());
    });
    measure_alloc("canon::digest(&snap) [isolated]", 200, || {
        black_box(jackdaw_core::canon::digest(&snap));
    });
    measure_alloc("canon::digest(&game.snapshot())", 200, || {
        black_box(jackdaw_core::canon::digest(&game.snapshot()));
    });
    measure_alloc("Action::from_json(json!(PlayHand))", 1000, || {
        black_box(
            Action::from_json(&serde_json::json!(["PlayHand", [0, 1, 2, 3, 4]])).unwrap(),
        );
    });
}
