"""Observation-version provenance checks shared by the readout tools (notes/decisions/shop09_plan.md section 5).

Rows played with obs v1 and obs v2 must never be paired silently. Every check here refuses by raising
`ObsVersionError` with a named reason; no check returns a soft "unknown". Two helpers return None by design, and the
checks turn that None into a refusal: `versions()` for an absent version and `split_name()` for a name that is not
`run_sK...`.

    from obs_version import (CrossTrained, ObsVersionError, check_cross_trained, check_pair, name_matches_provenance,
                             normalize_pinned, split_name)

- `versions(prov)`: (eval_obs_version, trained_obs_version) of a provenance dict, None where absent.
- `name_matches_provenance(name, prov)`: a name carrying `+ov2` must have eval_obs_version v2; a name without it must not.
- `normalize_pinned(prov, manifest_entry)`: provenance without versions is accepted only when it is, byte for byte in
  canonical JSON, one of the individually pinned v1 references of the shop09 manifest; it is then labelled v1/v1.
  Anything else with missing versions is refused (missing never normalises to v1 or v2).
- `check_pair(name_a, prov_a, name_b, prov_b, allow_pinned=None)`: refuses a pair of different eval_obs_version
  unless the v1 side is a pinned reference named in `allow_pinned` (the plan's section 6 exception). Pairs of
  different trained_obs_version are always refused, unless the caller passes the shop10 capability
  `cross_trained=CrossTrained(...)` (only scripts/shop10_check.py, after validity; `check_cross_trained`).
- `split_name(name)`: (run, copy K, `+...` suffix) of a cell name, or None when the name has another shape.

Where the versions live. A provenance dict is a panel identity (`rust_shop_panel.identity()`, the `identity` of a
results.json job, or a recorded `shop_baseline/<name>/identity.json`). The build adds the versions to v2 identities
only (blast/README.md decision 5); the proposed shape is an `obs` block (blast/versioning_readers.md 1.4):
    {"obs": {"eval_obs_version": "v2", "trained_obs_version": "v1", "v2_digest": "..."}}
`versions()` reads that block, or the same keys at the top level. When this module and scripts/shop10_check.py read an
identity, they name the block and the keys only through OBS_KEY, EVAL, TRAINED and DIGEST (V2_FIELDS). The literals
also appear where the keys are written: the producer `rust_shop_panel.identity()`, the frozen scripts/shop09_check.py
(its pinned v1 labels and its output JSON) and shop10_check's validity output. A rename changes all of them.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Mapping

OBS_KEY = "obs"                                                   # the identity block holding the version fields
EVAL, TRAINED = "eval_obs_version", "trained_obs_version"
DIGEST = "v2_digest"                                              # the frozen v2 source digest of the identity
V2_FIELDS = (EVAL, TRAINED, DIGEST)                               # a v2 identity must carry all three, non-empty
PINNED_KEY = "pinned"                                             # set by normalize_pinned: the pinned reference's name
OV2_TAG = "ov2"                                                   # the `+ov2` name component


class ObsVersionError(ValueError):
    """A refused pairing, name or provenance (the message names the reason)."""


def obs_fields(prov: dict | None) -> dict:
    """The version fields of a provenance dict: its `obs` block when present, else its top level."""
    prov = prov or {}
    block = prov.get(OBS_KEY)
    return block if isinstance(block, dict) else prov


def versions(prov: dict | None) -> tuple[str | None, str | None]:
    f = obs_fields(prov)
    return f.get(EVAL), f.get(TRAINED)


def has_ov2(name: str) -> bool:
    """True when `+ov2` is one of the name's `+` components (shop04c_s1+ov2, shop04c_s1+ov2+shopAO)."""
    return OV2_TAG in name.split("+")[1:]


def canonical_sha256(prov: dict) -> str:
    """sha256 of the provenance dict as canonical JSON (sorted keys, no spaces): a content binding independent of the
    file's indentation."""
    return hashlib.sha256(json.dumps(prov, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def name_matches_provenance(name: str, prov: dict | None) -> bool:
    """True when the name and the provenance agree on obs v2; raises ObsVersionError otherwise. A `+ov2` name with no
    eval_obs_version is refused (missing never normalises to v2)."""
    ev, _ = versions(prov)
    if has_ov2(name):
        if ev is None:
            raise ObsVersionError(f"{name}: a +ov2 name whose provenance has no {EVAL} (missing never normalises to v2)")
        if ev != "v2":
            raise ObsVersionError(f"{name}: a +ov2 name whose provenance has {EVAL}={ev!r}, not 'v2'")
    elif ev == "v2":
        raise ObsVersionError(f"{name}: provenance has {EVAL}='v2' but the name carries no +ov2")
    return True


def normalize_pinned(prov: dict | None, manifest_entry: dict | None) -> dict:
    """The provenance with both versions present. Provenance that already has both is returned unchanged. Provenance
    missing either is labelled v1/v1 only when `manifest_entry` is given and the provenance's canonical digest equals
    the entry's `identity_canonical_sha256` (one individually pinned reference); otherwise ObsVersionError."""
    ev, tv = versions(prov)
    if ev is not None and tv is not None:
        return prov
    if ev is not None or tv is not None:
        raise ObsVersionError(f"provenance carries only one of {EVAL} / {TRAINED} ({ev!r}, {tv!r}); refused")
    if manifest_entry is None:
        raise ObsVersionError("provenance without obs versions that is not a pinned reference (a legacy or unpinned "
                              "cache); missing versions are never normalised")
    if prov is None or canonical_sha256(prov) != manifest_entry.get("identity_canonical_sha256"):
        raise ObsVersionError(f"provenance without obs versions does not match the pinned reference "
                              f"{manifest_entry.get('name')!r} (canonical identity digest differs); refused")
    return {**prov, OBS_KEY: {EVAL: "v1", TRAINED: "v1", PINNED_KEY: manifest_entry["name"]}}


def check_pair(name_a: str, prov_a: dict | None, name_b: str, prov_b: dict | None, allow_pinned=None, *,
               cross_trained: "CrossTrained | None" = None) -> str:
    """Refuses (ObsVersionError) a pair whose sides may not be compared. Both sides need both versions (run
    `normalize_pinned` first on a pinned reference) and a name that matches its provenance. Same versions: returns
    "same". Different eval_obs_version: returns "pinned-exception" only for v1 against v2 where the v1 side's name is in
    `allow_pinned` and its provenance was labelled by `normalize_pinned` for that name; otherwise refused.

    shop10 (plan section 3, "Version exception"): `cross_trained`, a `CrossTrained` capability, hands the pair to
    `check_cross_trained` instead; only `scripts/shop10_check.py` passes it, after validity. Without it this function is
    unchanged: pairs of different trained_obs_version are refused for every caller."""
    if cross_trained is not None:
        if allow_pinned is not None:
            raise ObsVersionError("cross_trained and allow_pinned together: the two exceptions are never combined")
        return check_cross_trained(name_a, prov_a, name_b, prov_b, cross_trained)
    sides = []
    for name, prov in ((name_a, prov_a), (name_b, prov_b)):
        ev, tv = versions(prov)
        if ev is None or tv is None:
            raise ObsVersionError(f"{name}: provenance lacks {EVAL} / {TRAINED}; pairing refused")
        name_matches_provenance(name, prov)
        sides.append((name, prov, ev, tv))
    (na, pa, ea, ta), (nb, pb, eb, tb) = sides
    if ta != tb:
        raise ObsVersionError(f"{na} ({TRAINED}={ta}) and {nb} ({TRAINED}={tb}): different trained versions; refused")
    if ea == eb:
        return "same"
    if {ea, eb} != {"v1", "v2"}:
        raise ObsVersionError(f"{na} ({EVAL}={ea}) and {nb} ({EVAL}={eb}): cross-version pair refused")
    v1_name, v1_prov = (na, pa) if ea == "v1" else (nb, pb)
    pinned = set(allow_pinned or ())
    if v1_name not in pinned or obs_fields(v1_prov).get(PINNED_KEY) != v1_name:
        raise ObsVersionError(f"{na} ({EVAL}={ea}) and {nb} ({EVAL}={eb}): cross-version pair refused; the v1 side "
                              f"{v1_name} is not a pinned reference of the manifest")
    return "pinned-exception"


# ------------------------------------------------------------------------------------------------ shop10 capability
@dataclass(frozen=True)
class CrossTrained:
    """The shop10 cross-trained capability (plan section 3): the frozen allow-list of (v2-trained name, v1-trained name)
    pairs, the frozen v2 digest, the run prefixes whose models were trained on v2, and the pinned expected identity of
    every name in the allow-list. `scripts/shop10_check.py` builds it from its pins after validity; no other caller."""
    allow: frozenset
    v2_digest: str
    expected: Mapping[str, dict]
    v2_trained_runs: tuple = ("shop10v",)


NAME_RE = re.compile(r"^(?P<run>[a-z][a-z0-9]*)_s(?P<k>[0-9]+)(?P<rest>(\+[A-Za-z0-9]+)*)$")


def split_name(name: str) -> tuple[str, int, str] | None:
    """(run, copy K, `+...` suffix) of a cell name such as shop10v_s2+ov2+shopAO; None when it has another shape."""
    m = NAME_RE.match(name or "")
    return (m["run"], int(m["k"]), m["rest"]) if m else None


def check_cross_trained(name_a: str, prov_a: dict | None, name_b: str, prov_b: dict | None, cap: CrossTrained) -> str:
    """Returns "cross-trained-exception" for an allowed pair, else ObsVersionError naming the first failed condition:
    both sides carry both versions and the v2 digest and match their names; eval v2 on both sides; trained v2 against
    trained v1 exactly, the v2-trained side a run of `cap.v2_trained_runs`; the same copy K and the same arm; the
    (v2-trained, v1-trained) pair in the frozen allow-list; both digests equal to the frozen digest; each full identity
    equal (canonical JSON) to its pinned expected identity, which itself carries the frozen digest."""
    sides = []
    for name, prov in ((name_a, prov_a), (name_b, prov_b)):
        f = obs_fields(prov)
        missing = [k for k in V2_FIELDS if not f.get(k)]
        if missing:
            raise ObsVersionError(f"{name}: provenance lacks {missing}; cross-trained pair refused")
        name_matches_provenance(name, prov)
        sides.append((name, prov, f[EVAL], f[TRAINED], f[DIGEST]))
    (na, pa, ea, ta, da), (nb, pb, eb, tb, db) = sides
    if ea != "v2" or eb != "v2":
        raise ObsVersionError(f"{na} ({EVAL}={ea}) and {nb} ({EVAL}={eb}): a cross-trained pair is evaluated on v2 on "
                              "both sides; refused")
    if {ta, tb} != {"v1", "v2"} or ta == tb:
        raise ObsVersionError(f"{na} ({TRAINED}={ta}) and {nb} ({TRAINED}={tb}): not trained v2 against trained v1; "
                              "refused")
    (n2, p2), (n1, p1) = ((na, pa), (nb, pb)) if ta == "v2" else ((nb, pb), (na, pa))
    s2, s1 = split_name(n2), split_name(n1)
    if s2 is None or s1 is None:
        raise ObsVersionError(f"{n2} / {n1}: a name without a run_sK shape; refused")
    if s2[0] not in cap.v2_trained_runs:
        raise ObsVersionError(f"{n2}: provenance says trained v2 but {s2[0]} is not a v2-trained run "
                              f"{list(cap.v2_trained_runs)} (reversed or wrong version labels); refused")
    if s1[0] in cap.v2_trained_runs:
        raise ObsVersionError(f"{n1}: provenance says trained v1 but {s1[0]} is a v2-trained run; refused")
    if s2[1] != s1[1]:
        raise ObsVersionError(f"{n2} and {n1}: different copies (s{s2[1]} vs s{s1[1]}); refused")
    if s2[2] != s1[2]:
        raise ObsVersionError(f"{n2} and {n1}: different arms ({s2[2]!r} vs {s1[2]!r}); refused")
    if (n2, n1) not in cap.allow:
        raise ObsVersionError(f"({n2}, {n1}): not in the frozen allow-list; refused")
    for name, prov in ((n2, p2), (n1, p1)):
        if obs_fields(prov)[DIGEST] != cap.v2_digest:
            raise ObsVersionError(f"{name}: {DIGEST} {str(obs_fields(prov)[DIGEST])[:16]} is not the frozen "
                                  f"{cap.v2_digest[:16]}; refused")
        want = cap.expected.get(name)
        if not isinstance(want, dict):
            raise ObsVersionError(f"{name}: no pinned expected identity; refused")
        if obs_fields(want).get(DIGEST) != cap.v2_digest:
            raise ObsVersionError(f"{name}: the pinned expected identity carries another v2 digest; refused")
        if canonical_sha256(prov) != canonical_sha256(want):
            raise ObsVersionError(f"{name}: identity differs from its pinned expected identity; refused")
    return "cross-trained-exception"
