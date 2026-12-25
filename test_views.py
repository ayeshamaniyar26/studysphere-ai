from modules.study_views import conversation, deck, preview


def test_reading_pane():
    assert "&lt;script&gt;" in preview("<script>")


def test_sources():
    html = conversation("<q>", "**Fact** 【A.txt §1】 [A.txt §1] [other] <script>")
    assert html.count("[1]") == 2 and html.count("Section 1") == 1
    assert "<strong>Fact</strong>" in html and "[other]" in html
    assert "<q>" not in html and "<script>" not in html


def test_deck():
    state = {
        "pos": 0,
        "cards": [{"front": "Prompt", "back": "Solution"}],
        "studied": set(),
        "flipped": False,
    }
    assert "Prompt" in deck(state) and "Solution" not in deck(state)
    state.update(flipped=True, studied={0})
    assert "Solution" in deck(state) and "1 of 1 studied" in deck(state)
