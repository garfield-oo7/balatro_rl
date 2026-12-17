

@pytest.mark.parametrize("flags", [["--shop", "C"], ["--shop-pool", "2"], ["--spectral-nudge", "0.5"], ["--pack-rules"],
                                   ["--am-rule"], ["--teacher-labels", "x", "--init-from", "x.zip"],
                                   ["--shop-teacher", "x", "--shop-teacher-lineage", "s1", "--init-from", "x.zip"]])
def test_the_shop_era_flags_are_refused(flags, capsys):
    """AO cut deletion step: scripted shop C, the Spectral and AM layers and the teachers left with their modules; the
    options stay in the parser (recorded manifests keep their args) and check_args refuses them."""
    with pytest.raises(SystemExit):
        parse(["--native", "--discard-menu", *flags])
    assert "retired in the AO cut" in capsys.readouterr().err
