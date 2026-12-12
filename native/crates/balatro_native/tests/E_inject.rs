//! G1-E, injected branches: Aura (hand cards with and without editions), Cerulean Bell, Bell with a 10-card hand and a
//! whole-table overflow, the idle-only fallback (with and without Bell). Reference `tests/data/E_inject.json`, written
//! by `tests/test_native_E_inject.py` from the Python stack (real `_enumerate_actions` and `RunWrapper.action_masks`).
//! Per case: the game from the snapshot, its vanilla mask, `enumerate` from `default_rng(rng_seed)`; the table, the RNG
//! state after, the forced card and the wrapper mask must equal the reference.
#![allow(non_snake_case)]

use balatro_native::nprng::NpRng;
use balatro_native::table;
use balatro_native::fixtures::table_entry;
use jackdaw_core::game::Game;
use jackdaw_env::mask::{ActionMask, Legality};

#[test]
fn g1_e_injected_branches() {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/data/E_inject.json");
    let cases: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
    let mut n = 0;
    for c in cases.as_array().unwrap() {
        let name = c["name"].as_str().unwrap();
        let a = c["actions"].as_u64().unwrap() as usize;
        let snap: serde_json::Value = serde_json::from_str(c["snap"].as_str().unwrap()).unwrap();
        let game = Game::from_snapshot(&snap).unwrap();
        let mask = ActionMask::of(&game, Legality::Vanilla);
        let mut rng = NpRng::default_rng(u128::from(c["rng_seed"].as_u64().unwrap()));
        let t = table::enumerate(&game, &mask, game.gs.phase, &mut rng, a, false).unwrap();
        let want: Vec<_> = c["table"].as_array().unwrap().iter().map(table_entry).collect();
        assert_eq!(t, want, "{name}: table");
        let st = rng.state();
        let r = &c["np_rng"];
        let got = [st.state.to_string(), st.inc.to_string()];
        assert_eq!(got, [r[0].as_str().unwrap(), r[1].as_str().unwrap()], "{name}: PCG64 state");
        assert_eq!((u64::from(st.has_uint32), u64::from(st.uinteger)), (r[2].as_u64().unwrap(), r[3].as_u64().unwrap()),
                   "{name}: buffered u32");
        let forced = c["forced_card"].as_u64().map(|v| v as usize);
        assert_eq!(mask.forced_card, forced, "{name}: forced card from the snapshot");
        let wm: String = table::wrapper_mask(&t, mask.forced_card, a, &table::consumable_maxes(&game)).iter().map(|&b| if b { '1' } else { '0' }).collect();
        assert_eq!(wm, c["wrapper_mask"].as_str().unwrap(), "{name}: wrapper mask");
        println!("E-inject {name}: table {} entries, forced {forced:?}, rng moved {}: equal", t.len(), c["rng_moved"]);
        n += 1;
    }
    assert_eq!(n, 8);
}
