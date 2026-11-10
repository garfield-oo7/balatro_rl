//! Piece C: `structural_combos` against Python's on 5,200 generated hands (`tests/data/gen_c_combos.py`).
use balatro_native::combos::structural_combos;
use balatro_native::types::CardKey;

#[test]
fn c_combos_vectors() {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/data/c_combos.json");
    let v: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
    let cases = v["cases"].as_array().unwrap();
    let mut bad = 0;
    for (n, c) in cases.iter().enumerate() {
        let hand: Vec<CardKey> = c["hand"]
            .as_array()
            .unwrap()
            .iter()
            .enumerate()
            .map(|(i, x)| CardKey {
                sort_id: i as u32,
                rank_id: x[0].as_u64().unwrap() as u8,
                suit: x[1].as_u64().unwrap() as u8,
                nominal: x[2].as_u64().unwrap() as u8,
                face_down: false,
            })
            .collect();
        let want: Vec<Vec<usize>> = c["combos"]
            .as_array()
            .unwrap()
            .iter()
            .map(|t| t.as_array().unwrap().iter().map(|i| i.as_u64().unwrap() as usize).collect())
            .collect();
        let got = structural_combos(&hand);
        if got != want {
            bad += 1;
            if bad < 10 {
                println!("case {n}: hand {} python {want:?} rust {got:?}", c["hand"]);
            }
        }
    }
    println!("c_combos: {} cases, {bad} differences", cases.len());
    assert!(cases.len() >= 5000);
    assert_eq!(bad, 0);
}
