"""Observation-version provenance checks shared by the readout tools (notes/decisions/shop09_plan.md section 5).

Rows played with obs v1 and obs v2 must never be paired silently. Every function here refuses by raising
`ObsVersionError` with a named reason; nothing returns a soft "unknown".

    from obs_version import ObsVersionError, check_pair, name_matches_provenance, normalize_pinned

- `versions(prov)`: (eval_obs_version, trained_obs_version) of a provenance dict, None where absent.
- `name_matches_provenance(name, prov)`: a name carrying `+ov2` must have eval_obs_version v2; a name without it must not.
- `normalize_pinned(prov, manifest_entry)`: provenance without versions is accepted only when it is, byte for byte in
  canonical JSON, one of the individually pinned v1 references of the shop09 manifest; it is then labelled v1/v1.
  Anything else with missing versions is refused (missing never normalises to v1 or v2).
- `check_pair(name_a, prov_a, name_b, prov_b, allow_pinned=None)`: refuses a pair of different eval_obs_version
  unless the v1 side is a pinned reference named in `allow_pinned` (the plan's section 6 exception). Pairs of
  different trained_obs_version are always refused.

Where the versions live. A provenance dict is a panel identity (`rust_shop_panel.identity()`, the `identity` of a
results.json job, or a recorded `shop_baseline/<name>/identity.json`). The build adds the versions to v2 identities
only (blast/README.md decision 5); the proposed shape is an `obs` block (blast/versioning_readers.md 1.4):
    {"obs": {"eval_obs_version": "v2", "trained_obs_version": "v1", "v2_digest": "..."}}
`versions()` reads that block, or the same keys at the top level. If the build names the block or the digest key
differently, change OBS_KEY / V2_FIELDS here (the only place they are named).
"""
from __future__ import annotations

import hashlib
import json

OBS_KEY = "obs"                                                   # the identity block holding the version fields
EVAL, TRAINED = "eval_obs_version", "trained_obs_version"
V2_FIELDS = (EVAL, TRAINED, "v2_digest")                          # a v2 identity must carry all three, non-empty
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


def check_pair(name_a: str, prov_a: dict | None, name_b: str, prov_b: dict | None, allow_pinned=None) -> str:
    """Refuses (ObsVersionError) a pair whose sides may not be compared. Both sides need both versions (run
    `normalize_pinned` first on a pinned reference) and a name that matches its provenance. Same versions: returns
    "same". Different eval_obs_version: returns "pinned-exception" only for v1 against v2 where the v1 side's name is in
    `allow_pinned` and its provenance was labelled by `normalize_pinned` for that name; otherwise refused."""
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
