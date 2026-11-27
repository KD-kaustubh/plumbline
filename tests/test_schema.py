import pytest
from pydantic import ValidationError

from plumbline.schema import Extraction, Finding, worst


def test_finding_requires_evidence():
    with pytest.raises(ValidationError):
        Finding(code="MATCH", message="ok", evidence=[])


def test_worst_picks_highest_severity():
    assert worst(["MATCH", "SHORT", "WRONG_LOCATION"]) == "WRONG_LOCATION"
    assert worst(["MATCH"]) == "MATCH"


def test_extraction_json_schema_is_strict_compatible():
    s = Extraction.model_json_schema()
    assert "doc_type" in s["required"]
