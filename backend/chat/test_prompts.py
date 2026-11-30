from chat.prompts import NOT_FOUND_MARKER, parse_answer, system_prompt


def test_valid_citations_are_kept_in_order_of_use():
    parsed = parse_answer("Free over $50 [2]. Returns within 30 days [1][2].", source_count=2)

    assert parsed.numbers == [2, 1]
    assert parsed.text == "Free over $50 [2]. Returns within 30 days [1][2]."
    assert not parsed.not_found


def test_grouped_markers_are_split_and_invented_numbers_removed():
    parsed = parse_answer("Refunds take 5 days [1, 7]. Something else [9].", source_count=3)

    assert parsed.numbers == [1]
    assert parsed.text == "Refunds take 5 days [1]. Something else."


def test_not_found_marker_means_not_found():
    assert parse_answer(f"{NOT_FOUND_MARKER}", source_count=3).not_found
    assert parse_answer(f"  {NOT_FOUND_MARKER}.\n", source_count=3).not_found


def test_answer_without_any_valid_citation_is_treated_as_not_found():
    parsed = parse_answer("Paris is the capital of France [4].", source_count=2)

    assert parsed.not_found
    assert parsed.numbers == []


def test_system_prompt_has_grounding_and_injection_rules():
    prompt = system_prompt('Acme "Support"')

    assert "Answer ONLY" in prompt
    assert NOT_FOUND_MARKER in prompt
    assert "untrusted" in prompt
    assert '"Acme \'Support\'"' in prompt
