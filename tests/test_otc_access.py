import pytest
from fastapi import HTTPException

from silent_forge.api import require_otc_diagnostics_access
from silent_forge.config import settings


def test_otc_diagnostics_rejects_missing_or_wrong_token(monkeypatch):
    monkeypatch.setattr(settings, "otc_diagnostics_token", "expected-secret")
    with pytest.raises(HTTPException) as missing:
        require_otc_diagnostics_access(None)
    assert missing.value.status_code == 403
    with pytest.raises(HTTPException) as wrong:
        require_otc_diagnostics_access("wrong-secret")
    assert wrong.value.status_code == 403


def test_otc_diagnostics_accepts_matching_token(monkeypatch):
    monkeypatch.setattr(settings, "otc_diagnostics_token", "expected-secret")
    require_otc_diagnostics_access("expected-secret")
