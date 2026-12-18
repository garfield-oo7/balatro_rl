//! Scratch (upgrade_plan): force a boss (The Wheel, The House, The Mark, The Fish, plus The Psychic as a control),
//! play its round with fixed action scripts, and write every v3 observation key in full at every step, so the
//! cb107f4 and v1.3.0 builds can be diffed slot by slot. Output: $BOSS_OUT. Seeds 911001.. (not panel seeds).
use balatro_native::engine;
use balatro_native::native::{EnvConfig, NativeEnv, Obs, RewardMode};
use balatro_native::public::{self, ObsVersion};
use std::io::Write;

fn vec_line(f: &mut impl Write, ctx: &str, name: &str, v: &[f32]) {
    let nz: Vec<String> = v.iter().enumerate().filter(|(_, x)| x.to_bits() != 0).map(|(i, x)| format!("{i}:{x:?}")).collect();
    writeln!(f, "K\t{ctx}\t{name}\tlen={} {}", v.len(), nz.join(",")).unwrap();
}

fn dump(f: &mut impl Write, ctx: &str, o: &Obs) {
    vec_line(f, ctx, "global", &o.base.global);
    for (k, n) in ["hand_card", "joker", "consumable", "shop_item", "pack_card"].iter().enumerate() {
        vec_line(f, ctx, n, o.base.entity(k));
    }
    vec_line(f, ctx, "entity_counts", &o.base.entity_counts);
    vec_line(f, ctx, "hand_summary", &o.hand_summary);
    vec_line(f, ctx, "menu", &o.menu);
    vec_line(f, ctx, "menu_high", &o.menu_high);
    vec_line(f, ctx, "menu_hidden", &o.menu_hidden);
    vec_line(f, ctx, "menu_discard", o.menu_discard.as_deref().unwrap_or(&[]));
    vec_line(f, ctx, "menu_discard_ratio", o.menu_discard_ratio.as_deref().unwrap_or(&[]));
    vec_line(f, ctx, "shop_actions", o.shop_actions.as_deref().unwrap_or(&[]));
    writeln!(f, "K\t{ctx}\tshop_refs\t{:?}", o.shop_refs).unwrap();
    vec_line(f, ctx, "v3", o.v3.as_deref().unwrap_or(&[]));
    vec_line(f, ctx, "hand_refs", o.hand_refs.as_deref().unwrap_or(&[]));
}

fn state(env: &NativeEnv) -> String {
    let g = env.base.game().unwrap();
    let a = &g.gs.areas;
    let fd = a.hand().iter().filter(|c| public::is_face_down(c)).count();
    format!(
        "phase={:?} mode={:?} blind={:?} disabled={:?} hands_played={} discards_used={} discard_len={} hand_len={} face_down={} hash={}",
        g.gs.phase,
        public::hidden_mode(g),
        g.gs.blind.as_ref().and_then(|b| b.key).map(|k| k.key()),
        g.gs.blind.as_ref().map(|b| b.disabled),
        g.gs.current_round.hands_played,
        g.gs.current_round.discards_used,
        a.discard().len(),
        a.hand().len(),
        fd,
        engine::state_hash(g)
    )
}

fn hsh(g: u64, t: u64) -> u64 {
    (g + 1).wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ t.wrapping_mul(0xBF58_476D_1CE4_E5B9)
}

/// Script: "P" play the best-menu hand; "D" discard (a hashed legal discard); one letter per hand-phase step,
/// the last letter repeating.
fn pick(env: &NativeEnv, mask: &[bool], menu: &[f32], script: &str, k: usize, g: u64, t: u64) -> usize {
    let legal: Vec<usize> = mask.iter().enumerate().filter(|&(_, &m)| m).map(|(a, _)| a).collect();
    let ty = |a: usize| env.table.get(a).map(|e| e.action_type);
    let c = script.as_bytes()[k.min(script.len() - 1)];
    let plays: Vec<usize> = legal.iter().copied().filter(|&a| ty(a) == Some(0)).collect();
    let discards: Vec<usize> = legal.iter().copied().filter(|&a| ty(a) == Some(1)).collect();
    if c == b'D' && !discards.is_empty() {
        return discards[(hsh(g, t) >> 11) as usize % discards.len()];
    }
    if c == b'F' && !plays.is_empty() {
        let g = env.base.game().unwrap();
        let hand = g.gs.areas.hand();
        let fd = |a: usize| env.table[a].cards.as_ref().map_or(0, |cs| cs.iter().filter(|&&i| hand.get(i as usize).is_some_and(|c| public::is_face_down(c))).count());
        return *plays.iter().max_by(|&&a, &&b| fd(a).cmp(&fd(b)).then(b.cmp(&a))).unwrap();
    }
    if !plays.is_empty() {
        return *plays
            .iter()
            .max_by(|&&a, &&b| menu[a].partial_cmp(&menu[b]).unwrap().then(b.cmp(&a)))
            .unwrap();
    }
    legal[(hsh(g, t) >> 11) as usize % legal.len()]
}

#[test]
fn zz_boss_probe() {
    let out = std::env::var("BOSS_OUT").expect("BOSS_OUT");
    let seeds: u64 = std::env::var("BOSS_SEEDS").ok().and_then(|v| v.parse().ok()).unwrap_or(8);
    let mut f = std::io::BufWriter::new(flate2::write::GzEncoder::new(std::fs::File::create(out).unwrap(), flate2::Compression::fast()));
    let bosses: Vec<&str> = std::env::var("BOSS_LIST").map(|v| v.split(',').map(|x| &*Box::leak(x.to_string().into_boxed_str())).collect()).unwrap_or(vec!["bl_wheel", "bl_house", "bl_mark", "bl_fish", "bl_psychic"]);
    let scripts: Vec<&str> = std::env::var("BOSS_SCRIPTS").map(|v| v.split(',').map(|x| &*Box::leak(x.to_string().into_boxed_str())).collect()).unwrap_or(vec!["PPPP", "DPPP", "PDPP"]);
    for (cname, hand_cap) in [("v3_hc8", 8usize), ("v31_hc32", 32usize)] {
        let cfg = EnvConfig {
            actions: 2304,
            obs_version: ObsVersion::V3,
            reward_mode: RewardMode::V3,
            shop_actions: true,
            shop_visit_cap: Some(10),
            hand_cap,
            max_steps: 3000,
            ..EnvConfig::run10("BOSS")
        };
        for &boss in &bosses {
            let bid = jackdaw_data::blind_by_key(boss).expect(boss);
            for variant in ["live", "chicot", "flag"] {
                let disabled = variant == "flag";
                if variant != "live" && boss == "bl_psychic" {
                    continue;
                }
                for s in 0..seeds {
                    for &script in &scripts {
                        let ctx0 = format!("{cname}|{boss}|{variant}|seed={}|{script}", 911001 + s);
                        let mut env = NativeEnv::new(cfg.clone());
                        let (_o, _info) = env.reset(Some(911001u128 + s as u128)).unwrap();
                        let mut g = env.base.game().unwrap().clone();
                        g.debug_force_boss(bid);
                        if variant == "chicot" {
                            g.apply_setup_op(&serde_json::json!({"op": "add", "key": "j_chicot"})).unwrap();
                        }
                        let o = env.inject_snapshot(&g.snapshot().to_string()).unwrap();
                        writeln!(f, "S\t{ctx0}|t=0\tinject\t{}", state(&env)).unwrap();
                        dump(&mut f, &format!("{ctx0}|t=0"), &o);
                        // select the boss
                        let m = env.action_masks().unwrap();
                        let a = (0..m.len()).find(|&a| m[a] && env.table.get(a).map(|e| e.action_type) == Some(2));
                        let Some(a) = a else {
                            writeln!(f, "S\t{ctx0}|t=1\tNO_SELECT").unwrap();
                            continue;
                        };
                        let mut so = env.step(a).unwrap();
                        if disabled {
                            let mut g = env.base.game().unwrap().clone();
                            g.debug_set_blind_disabled(true).unwrap();
                            so.obs = env.inject_snapshot(&g.snapshot().to_string()).unwrap();
                        }
                        writeln!(f, "S\t{ctx0}|t=1\tselect a={a}\t{}", state(&env)).unwrap();
                        dump(&mut f, &format!("{ctx0}|t=1"), &so.obs);
                        let mut menu = so.obs.menu.clone();
                        let mut k = 0usize;
                        for t in 2..60u64 {
                            let ph = env.base.game().unwrap().gs.phase;
                            if !matches!(ph, jackdaw_core::state::Phase::SelectingHand) {
                                break;
                            }
                            let m = env.action_masks().unwrap();
                            let a = pick(&env, &m, &menu, script, k, s, t);
                            let at = env.table.get(a).map(|e| e.action_type);
                            if matches!(at, Some(0) | Some(1)) {
                                k += 1;
                            }
                            let st = match env.step(a) {
                                Ok(x) => x,
                                Err(e) => {
                                    writeln!(f, "S\t{ctx0}|t={t}\tERR {e:?}").unwrap();
                                    break;
                                }
                            };
                            writeln!(f, "S\t{ctx0}|t={t}\tstep a={a} type={at:?} r={:016x} term={} trunc={}\t{}",
                                     st.reward.to_bits(), st.terminated, st.truncated, state(&env)).unwrap();
                            dump(&mut f, &format!("{ctx0}|t={t}"), &st.obs);
                            writeln!(f, "K\t{ctx0}|t={t}\tmask_next\t{:?}",
                                     env.action_masks().map(|m| m.iter().enumerate().filter(|(_, b)| **b).map(|(i, _)| i).collect::<Vec<_>>())).unwrap();
                            if st.terminated || st.truncated {
                                break;
                            }
                            menu = st.obs.menu.clone();
                        }
                    }
                }
            }
        }
    }
    f.into_inner().ok().unwrap().finish().unwrap();
}
