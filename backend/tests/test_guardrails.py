from app.agent import guardrails


def test_diagnosis_language_gets_softened():
    text = "Based on your results, you have anemia."
    result = guardrails.check_and_soften(text)
    assert result.flagged
    assert "can't provide a diagnosis" in result.text


def test_medication_language_gets_softened():
    text = "You should take iron supplements twice a day."
    result = guardrails.check_and_soften(text)
    assert result.flagged
    assert "can't recommend medications" in result.text


def test_neutral_text_passes_through_unchanged():
    text = "Your hemoglobin decreased by 8% over the last two visits."
    result = guardrails.check_and_soften(text)
    assert not result.flagged
    assert result.text == text


def test_is_diagnosis_request_detects_common_phrasing():
    assert guardrails.is_diagnosis_request("Do I have diabetes?")
    assert guardrails.is_diagnosis_request("what's wrong with me?")
    assert not guardrails.is_diagnosis_request("What does hemoglobin measure?")


def test_is_medication_request_detects_common_phrasing():
    assert guardrails.is_medication_request("What medication should I take for this?")
    assert not guardrails.is_medication_request("What does this test measure?")
