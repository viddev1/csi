from spellout import to_phonetic


def test_reference_number():
    assert to_phonetic("CW118820") == "Charlie-Whiskey-1-1-8-8-2-0"


def test_container_number():
    assert to_phonetic("MSCU7182204") == "Mike-Sierra-Charlie-Uniform-7-1-8-2-2-0-4"


def test_lowercase_input_is_normalized():
    assert to_phonetic("cw114402") == to_phonetic("CW114402")


def test_ignores_separators():
    assert to_phonetic("CW-1188 20") == to_phonetic("CW118820")
