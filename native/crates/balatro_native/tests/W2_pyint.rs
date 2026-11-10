//! W2: `pyint.rs` against Python-generated vectors (`tests/data/pyint_w2.json`, `native/tools/gen_w2_pyint.py`, CPython
//! 3.13 in the project venv): `int(x)` of floats (large finite values up to f64's max, values around 2^53, 2^63,
//! 2^127, subnormals, nan/inf with Python's exception type and message), `a / b` of ints (rounding ties above
//! 2^53, subnormal and zero results, overflow), `float(a)` of ints, and the score consumers' arithmetic on huge
//! values (`min(3.0, s / need)` to float32, `s >= need`, `low <= actual <= high`, `hits / draws`).

use std::cmp::Ordering;

use balatro_native::pyint::{PyInt, PyNumError};
use serde_json::Value;

fn data() -> Value {
    let p = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/data/pyint_w2.json");
    serde_json::from_str(&std::fs::read_to_string(p).expect("pyint_w2.json")).unwrap()
}

fn int(s: &Value) -> PyInt {
    s.as_str().unwrap().parse().unwrap()
}

fn float(s: &Value) -> f64 {
    let t = s.as_str().unwrap();
    match t {
        "nan" => f64::NAN,
        "inf" => f64::INFINITY,
        "-inf" => f64::NEG_INFINITY,
        _ => t.parse().unwrap(),
    }
}

/// Our result against Python's `{"ok": repr}` / `{"err": [type, message]}`.
fn check<T>(want: &Value, got: Result<T, PyNumError>, same: impl Fn(&T, &Value) -> bool, what: &str) {
    match (want.get("ok"), want.get("err"), &got) {
        (Some(w), None, Ok(v)) => assert!(same(v, w), "{what}: want {w}"),
        (None, Some(e), Err(n)) => {
            assert_eq!(n.py_type(), e[0].as_str().unwrap(), "{what}: exception type");
            assert_eq!(n.message(), e[1].as_str().unwrap(), "{what}: exception message");
        }
        _ => panic!("{what}: want {want}, got {}", if got.is_ok() { "a value" } else { "an error" }),
    }
}

fn same_f64(v: &f64, w: &Value) -> bool {
    v.to_bits() == float(w).to_bits()
}

#[test]
fn pyint_w2_vectors() {
    let d = data();
    let mut n = [0usize; 4];
    for r in d["int_from_f64"].as_array().unwrap() {
        let x = float(&r[0]);
        check(&r[1], PyInt::from_f64(x), |v, w| *v == int(w), &format!("int({x:e})"));
        // the fast path agrees with the bare BigInt path
        if let Ok(v) = PyInt::from_f64(x) {
            assert_eq!(v.to_big(), balatro_native::pyint::py_int_from_f64(x).unwrap());
            assert_eq!(v.as_i128().is_some(), x.trunc().abs() < 2f64.powi(127) || x.trunc() == -(2f64.powi(127)));
        }
        n[0] += 1;
    }
    for r in d["truediv"].as_array().unwrap() {
        let (a, b) = (int(&r[0]), int(&r[1]));
        check(&r[2], a.truediv(&b), same_f64, &format!("{a} / {b}"));
        // the BigInt path on small operands too
        check(&r[2], balatro_native::pyint::py_truediv_int(&a.to_big(), &b.to_big()), same_f64, &format!("big {a} / {b}"));
        n[1] += 1;
    }
    for r in d["to_f64"].as_array().unwrap() {
        let a = int(&r[0]);
        check(&r[1], a.to_f64(), same_f64, &format!("float({a})"));
        n[2] += 1;
    }
    for c in d["consumers"].as_array().unwrap() {
        match c["kind"].as_str().unwrap() {
            "menu" => {
                let (s, need) = (int(&c["s"]), int(&c["need"]));
                let got = s.truediv(&need).map(|r| f64::from((if r < 3.0 { r } else { 3.0 }) as f32));
                check(&c["want"], got, same_f64, &format!("min(3.0, {s} / {need})"));
                assert_eq!(s >= need, c["clears"].as_bool().unwrap(), "{s} >= {need}");
            }
            "check" => {
                let (lo, hi, act) = (int(&c["low"]), int(&c["high"]), int(&c["actual"]));
                assert_eq!(lo <= act && act <= hi, c["match"].as_bool().unwrap(), "{lo} <= {act} <= {hi}");
                assert_eq!(lo.cmp(&act) != Ordering::Greater, lo <= act);
            }
            "hits" => {
                let (h, dr) = (c["hits"].as_u64().unwrap(), c["draws"].as_u64().unwrap());
                let got = f64::from(PyInt::from(h).truediv(&PyInt::from(dr)).unwrap() as f32);
                assert_eq!(got.to_bits(), float(&c["want"]).to_bits(), "{h} / {dr}");
            }
            k => panic!("unknown kind {k}"),
        }
        n[3] += 1;
    }
    println!("pyint W2: int(x) {} / a/b {} / float(a) {} / consumers {}: all equal to Python", n[0], n[1], n[2], n[3]);
    assert!(n.iter().all(|&k| k > 0));
}
