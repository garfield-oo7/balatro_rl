# The retired Python engine (removed 17 Nov 2026, owner's go)

All current work runs on the Rust engine. The Python-engine setups were removed: Mac `.balatro/` (jackdaw ca0c061)
and `~/jru/venvs/py-42404f6`; Linux `~/.cache/jdvenvs/py-42404f6` and `py-ca0c061`. Kept: Linux
`~/personal_projects/balatro_rl/.balatro` (42404f6), because it runs the local page server on port 8090.
Results from that era stay in git (`data/jackdaw_42404f6/`, `data/jackdaw_ca0c061/`, the notebook).

Saved so a setup can be rebuilt to re-check an old result:
- Exact package lists: `mac_dot_balatro_ca0c061.txt`, `mac_jru_venvs_py-42404f6.txt`, `linux_freezes.txt`.
- The engine's installed source for both commits: `archive/python_engine/jackdaw_py_{42404f6,ca0c061}.tar.gz`
  (sha256 in `jackdaw_py_source.sha256`), also on Linux `~/balatro_backup/from_mac/python_engine/`.

Rebuild (the git pin works while the upstream repository exists; otherwise unpack the tarball into site-packages):

```bash
uv venv .balatro --python 3.13
uv pip install --python .balatro/bin/python -r notes/decisions/disk/python_engine/mac_jru_venvs_py-42404f6.txt
```

17 test files that import the Python engine now skip with a reason pointing here. `tests/test_rs_*` comparisons
that need the 42404f6 setup skip when it is absent (`tests/conftest.py`); run them on Linux or after a rebuild.
