//! G0: `Game::new_run` through our crate equals `_core.Game.new("b_red", 1, seed).state_hash()` of the patched
//! wheel (tests/data/g0.json, native/tools/gen_g0.py). Also pyint against Python's int/int division and int().
use balatro_native::engine;
use balatro_native::pyint::{py_int_from_f64, py_truediv_int};
use num_bigint::BigInt;
use serde_json::Value;

fn data() -> Value {
    let text = std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/tests/data/g0.json")).unwrap();
    serde_json::from_str(&text).unwrap()
}

#[test]
fn g0_new_run_digest() {
    let d = data();
    let mut n = 0;
    for r in d["g0"].as_array().unwrap() {
        let seed = r["seed"].as_str().unwrap();
        let g = engine::new_run("b_red", 1, seed).unwrap();
        assert_eq!(engine::state_hash(&g), r["hash"].as_str().unwrap(), "G0 seed {seed}");
        // the snapshot round trip keeps the digest
        let back = engine::from_snapshot_text(&engine::snapshot_text(&g)).unwrap();
        assert_eq!(engine::state_hash(&back), engine::state_hash(&g));
        n += 1;
    }
    println!("G0: {n} seeds equal");
}

/// Parses a float.hex() string ("0x1.8p+1", "-0x0.0p+0", "inf").
fn from_hex(s: &str) -> f64 {
    let (neg, s) = s.strip_prefix('-').map_or((false, s), |r| (true, r));
    let s = s.trim_start_matches("0x");
    let (mant, exp) = s.split_once('p').unwrap();
    let (ip, fp) = mant.split_once('.').unwrap_or((mant, ""));
    let mut m = u64::from_str_radix(ip, 16).unwrap() as f64;
    let mut scale = 1.0 / 16.0;
    for c in fp.chars() {
        m += c.to_digit(16).unwrap() as f64 * scale;
        scale /= 16.0;
    }
    let v = m * 2f64.powi(exp.parse::<i32>().unwrap());
    if neg { -v } else { v }
}

#[test]
fn pyint_vectors() {
    let d = data();
    let mut n = 0;
    for r in d["truediv"].as_array().unwrap() {
        let a: BigInt = r[0].as_str().unwrap().parse().unwrap();
        let b: BigInt = r[1].as_str().unwrap().parse().unwrap();
        let want = from_hex(r[2].as_str().unwrap());
        assert_eq!(py_truediv_int(&a, &b).unwrap().to_bits(), want.to_bits(), "{a} / {b}");
        n += 1;
    }
    for r in d["int_from_f64"].as_array().unwrap() {
        let x = from_hex(r[0].as_str().unwrap());
        let want: BigInt = r[1].as_str().unwrap().parse().unwrap();
        assert_eq!(py_int_from_f64(x).unwrap(), want, "int({x})");
        n += 1;
    }
    println!("pyint: {n} vectors equal");
}
