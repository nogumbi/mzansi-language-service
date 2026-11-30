"""Integration tests against the real ctextcore engine.

Run with ``pytest -m integration``. They are skipped when Java 17+ is not
installed. The first run downloads isiZulu models, so it can take a while.
"""

import platform

import pytest
from fastapi.testclient import TestClient

from engine_contract import EngineContract
from mzansi_lang.domain import JavaNotAvailableError
from mzansi_lang.engines.java import check_java
from mzansi_lang.main import create_app


def _java_missing_reason() -> str | None:
    try:
        check_java()
    except JavaNotAvailableError as exc:
        return str(exc)
    return None


_REASON = _java_missing_reason()

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(_REASON is not None, reason=_REASON or ""),
]

# ctextcore's entity recogniser loads an x86_64 only native library.
APPLE_SILICON = platform.system() == "Darwin" and platform.machine() == "arm64"


@pytest.fixture(scope="module")
def real_engine():
    from mzansi_lang.engines.ctextcore_engine import CtextcoreEngine

    return CtextcoreEngine(memory="2G")


class TestCtextcoreEngineContract(EngineContract):
    supports_ner = not APPLE_SILICON

    @pytest.fixture
    def engine(self, real_engine):
        return real_engine


def test_analyse_through_the_api_with_ctextcore(real_engine):
    client = TestClient(create_app(engine=real_engine))
    response = client.post(
        "/analyse",
        json={
            "text": "UNelson Mandela wazalelwa eMvezo.",
            "language": "zu",
            "tasks": ["tokenise", "pos"],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["results"]["tokenise"][0]["text"] == "UNelson"
    assert all(token["pos"] for token in body["results"]["pos"])

    identified = client.post(
        "/identify-language", json={"text": "Ke a leboga thata, mme ke a go rata."}
    ).json()
    assert identified["language"] == {"code": "tn", "name": "Setswana"}
