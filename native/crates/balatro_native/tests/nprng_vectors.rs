//! nprng against numpy 2.5.4 vectors (tests/data/nprng_vectors.json, native/tools/gen_nprng_vectors.py).
use balatro_native::nprng::{NpRng, NpRngState, SeedSequence, crc32};
use serde_json::Value;
use sha2::{Digest, Sha256};

fn hex128(v: &Value) -> u128 {
    u128::from_str_radix(v.as_str().unwrap().trim_start_matches("0x"), 16).unwrap()
}

fn state_of(v: &Value) -> NpRngState {
    NpRngState {
        state: hex128(&v["state"]),
        inc: hex128(&v["inc"]),
        has_uint32: v["has_uint32"].as_u64().unwrap() != 0,
        uinteger: v["uinteger"].as_u64().unwrap() as u32,
    }
}

#[test]
fn numpy_vectors() {
    let text = std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/tests/data/nprng_vectors.json")).unwrap();
    let d: Value = serde_json::from_str(&text).unwrap();
    assert_eq!(d["numpy"], "2.5.4");
    let (mut n_choice, mut n_int) = (0, 0);
    for rec in d["seeds"].as_array().unwrap() {
        let seed: u128 = rec["seed"].as_str().unwrap().parse().unwrap();
        let ss = SeedSequence::new(seed);
        let gs: Vec<u32> = rec["generate_state_u32x8"].as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as u32).collect();
        assert_eq!(ss.generate_state_u32(8), gs, "generate_state seed {seed}");
        let r = NpRng::default_rng(seed);
        assert_eq!(r.state(), state_of(&rec["init"]), "init seed {seed}");
        let mut r2 = r.clone();
        for (i, x) in rec["raw5"].as_array().unwrap().iter().enumerate() {
            assert_eq!(u128::from(r2.next_u64()), hex128(x), "raw {i} seed {seed}");
        }
        let mut g = NpRng::default_rng(seed);
        for c in rec["choices"].as_array().unwrap() {
            let (n, k) = (c["n"].as_u64().unwrap() as usize, c["k"].as_u64().unwrap() as usize);
            let out = g.choice(n, k);
            if let Some(exp) = c.get("out") {
                let exp: Vec<usize> = exp.as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as usize).collect();
                assert_eq!(out, exp, "choice({n},{k}) seed {seed}");
            } else {
                let bytes: Vec<u8> = out.iter().flat_map(|&v| (v as i64).to_le_bytes()).collect();
                let h: String = Sha256::digest(&bytes).iter().map(|b| format!("{b:02x}")).collect();
                assert_eq!(h, c["sha256"].as_str().unwrap(), "choice({n},{k}) seed {seed}");
            }
            assert_eq!(g.state(), state_of(&c["after"]), "state after choice({n},{k}) seed {seed}");
            n_choice += 1;
        }
        let mut g = NpRng::default_rng(seed);
        for c in rec["integers"].as_array().unwrap() {
            let high = c["high"].as_u64().unwrap();
            assert_eq!(g.integers(high), c["v"].as_u64().unwrap(), "integers({high}) seed {seed}");
            assert_eq!(g.state(), state_of(&c["after"]), "state after integers({high}) seed {seed}");
            n_int += 1;
        }
    }
    // state round trip (a pending high half carried)
    let rt = &d["roundtrip"];
    let st = state_of(&rt["set"]);
    let mut g = NpRng::default_rng(1);
    g.set_state(st);
    assert_eq!(g.state(), st);
    let exp: Vec<usize> = rt["next"].as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as usize).collect();
    assert_eq!(g.choice(44, 7), exp);
    assert_eq!(g.state(), state_of(&rt["after"]));
    for c in d["crc32"].as_array().unwrap() {
        let crc = crc32(c["text"].as_str().unwrap().as_bytes());
        assert_eq!(u64::from(crc), c["crc"].as_u64().unwrap());
        if let Some(exp) = c.get("choice41_2") {
            let exp: Vec<usize> = exp.as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as usize).collect();
            assert_eq!(NpRng::default_rng(u128::from(crc)).choice(41, 2), exp);
        }
    }
    println!("nprng: {} seeds, {n_choice} choice calls, {n_int} integers calls: all equal", d["seeds"].as_array().unwrap().len());
}
