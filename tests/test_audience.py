from ytlab.audience import language_mix, script_language


def test_script_language_indic():
    assert script_language("यह भगवान शिव की कहानी है") == "hi"
    assert script_language("இது ஒரு கதை") == "ta"
    assert script_language("এটি একটি গল্প") == "bn"


def test_script_language_latin():
    assert script_language("This is the story of Lord Shiva") == "en"
    assert script_language("Esta es la historia de Shiva y el tiempo") == "es"


def test_language_mix_shares():
    mix = language_mix(
        [
            "This is a story",
            "This is another story",
            "यह एक कहानी है",
        ]
    )
    assert mix[0]["code"] == "en"
    assert mix[0]["share"] == 0.667
    assert mix[1]["code"] == "hi"


def test_language_mix_empty():
    assert language_mix([]) == []
