import pytest
from fastapi.testclient import TestClient

from mzansi_lang.api.dependencies import get_engine
from mzansi_lang.config import Settings
from mzansi_lang.domain import EngineError
from mzansi_lang.engines import FakeEngine
from mzansi_lang.engines.factory import build_engine
from mzansi_lang.main import create_app


@pytest.fixture
def client():
    return TestClient(create_app(engine=FakeEngine()))


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["engine"]["engine"] == "fake"


def test_languages_lists_full_names(client):
    body = client.get("/languages").json()
    names = [lang["name"] for lang in body]
    assert names == [
        "Afrikaans",
        "isiNdebele",
        "isiXhosa",
        "isiZulu",
        "Sesotho sa Leboa",
        "Sesotho",
        "Setswana",
        "Siswati",
        "Tshivenda",
        "Xitsonga",
        "English",
    ]
    english = next(lang for lang in body if lang["code"] == "en")
    assert english["tasks"] == ["sentences", "language_id"]


def test_tasks_lists_registered_tasks(client):
    names = [t["name"] for t in client.get("/tasks").json()]
    assert names == ["tokenise", "sentences", "pos", "entities", "language_id"]


def test_identify_language(client):
    response = client.post("/identify-language", json={"text": "Ngiyabonga kakhulu.\nDankie baie."})
    assert response.status_code == 200
    body = response.json()
    assert body["language"] == {"code": "zu", "name": "isiZulu"}
    assert [line["code"] for line in body["lines"]] == ["zu", "af"]


def test_identify_language_returns_null_when_unsure(client):
    body = client.post("/identify-language", json={"text": "qwerty"}).json()
    assert body["language"] is None


def test_analyse_returns_structured_results(client):
    text = "Sawubona Thabo. Unjani?"
    response = client.post(
        "/analyse",
        json={"text": text, "language": "zu", "tasks": ["tokenise", "sentences", "pos", "entities"]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["language"] == {"code": "zu", "name": "isiZulu"}
    assert body["detected"] is False
    tokens = body["results"]["tokenise"]
    assert tokens[0] == {"text": "Sawubona", "start": 0, "end": 8, "pos": None}
    assert [s["text"] for s in body["results"]["sentences"]] == ["Sawubona Thabo.", "Unjani?"]
    assert body["results"]["pos"][1]["pos"] == "NPP"
    assert body["results"]["entities"] == [{"text": "Thabo", "label": "MISC", "start": 9, "end": 14}]


def test_analyse_auto_detects_language(client):
    body = client.post("/analyse", json={"text": "Ke a leboga thata.", "tasks": ["tokenise"]}).json()
    assert body["detected"] is True
    assert body["language"]["code"] == "tn"


@pytest.mark.parametrize(
    "payload, code",
    [
        ({"text": "Bonjour", "language": "fr", "tasks": ["tokenise"]}, "unsupported_language"),
        ({"text": "Sawubona", "language": "zu", "tasks": ["stem"]}, "unknown_task"),
        ({"text": "Hello.", "language": "en", "tasks": ["pos"]}, "unsupported_task_language"),
        ({"text": "qwerty", "language": "auto", "tasks": ["tokenise"]}, "language_not_detected"),
    ],
)
def test_analyse_rejects_bad_requests_with_clear_400s(client, payload, code):
    response = client.post("/analyse", json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["message"]


@pytest.mark.parametrize(
    "payload",
    [
        {"text": "", "language": "zu", "tasks": ["tokenise"]},
        {"text": "   ", "language": "zu", "tasks": ["tokenise"]},
        {"text": "Sawubona", "language": "zu", "tasks": []},
        {"text": "x" * 5001, "language": "zu", "tasks": ["tokenise"]},
    ],
)
def test_analyse_validates_input_shape(client, payload):
    assert client.post("/analyse", json=payload).status_code == 422


def test_engine_failures_become_503s():
    class BrokenEngine(FakeEngine):
        def tokenise(self, text, language):
            raise EngineError("ctextcore failed to run 'tok' for 'zu': boom")

    client = TestClient(create_app(engine=BrokenEngine()))
    response = client.post("/analyse", json={"text": "Sawubona", "language": "zu", "tasks": ["tokenise"]})
    assert response.status_code == 503
    assert response.json()["error"] == {
        "code": "engine_unavailable",
        "message": "ctextcore failed to run 'tok' for 'zu': boom",
    }


def test_engine_can_be_swapped_with_dependency_overrides():
    app = create_app(engine=FakeEngine())
    app.dependency_overrides[get_engine] = lambda: FakeEngine(lexicon={"xh": frozenset({"molo"})})
    body = TestClient(app).post("/identify-language", json={"text": "Molo"}).json()
    assert body["language"]["code"] == "xh"


def test_engine_is_chosen_by_configuration():
    assert isinstance(build_engine(Settings(engine="fake")), FakeEngine)
    with pytest.raises(ValueError, match="Unknown engine 'spacy'"):
        build_engine(Settings(engine="spacy"))
    assert Settings.from_env({"MZANSI_ENGINE": " Fake "}).engine == "fake"


def test_demo_page_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Mzansi Language Service" in response.text
