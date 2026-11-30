# Mzansi Language Service

A small web service and demo page that makes South African language technology easy to use over HTTP. It wraps the [ctextcore](https://github.com/ctextdev/ctextcore) toolkit (tokenisers, sentence splitters, part of speech taggers, named entity recognisers and a language identifier for South Africa's official written languages) behind a clean JSON API.

> An independent portfolio project. It is not affiliated with, or endorsed by, North-West University or the South African Centre for Digital Language Resources.

## Why

South Africa has eleven official written languages. Nine of them are under-resourced in mainstream language technology. Tools such as ctextcore exist, but they need Python, Java and some knowledge of the toolkit to use. A small, well-documented web service lowers that barrier: any application, in any language, can tokenise, tag or identify isiZulu, Setswana or Tshivenda text with one HTTP request.

The project is also a compact example of clean architecture: SOLID design, an engine that can be swapped, and fast tests that do not need Java.

## Features

| Endpoint | Purpose |
| --- | --- |
| `GET /languages` | The 11 supported languages with full names and the tasks each supports |
| `GET /tasks` | The registered analysis tasks and their languages |
| `POST /identify-language` | Detects the language of each line and of the text as a whole |
| `POST /analyse` | Runs chosen tasks (`tokenise`, `sentences`, `pos`, `entities`, `language_id`) for a language or `auto` |
| `GET /health` | Service and engine status (does not start Java) |
| `GET /` | The demo page |
| `GET /docs` | Interactive OpenAPI documentation |

Supported languages: Afrikaans (`af`), isiNdebele (`nr`), isiXhosa (`xh`), isiZulu (`zu`), Sesotho sa Leboa (`nso`), Sesotho (`st`), Setswana (`tn`), Siswati (`ss`), Tshivenda (`ve`), Xitsonga (`ts`) and English (`en`). ctextcore offers tokenisation, tagging and entity recognition for the ten South African languages, and sentence splitting and language identification for English as well. Asking for a combination that does not exist (for example English part of speech tagging) gives a clear `400` error.

Models are downloaded lazily, once per language and task, the first time they are needed.

### Example

```bash
curl -s localhost:8000/analyse -H 'content-type: application/json' -d '{
  "text": "UNelson Mandela wazalelwa eMvezo.",
  "language": "zu",
  "tasks": ["tokenise", "pos"]
}'
```

```json
{
  "language": {"code": "zu", "name": "isiZulu"},
  "detected": false,
  "results": {
    "tokenise": [{"text": "UNelson", "start": 0, "end": 7, "pos": null}, "..."],
    "pos": [{"text": "UNelson", "start": 0, "end": 7, "pos": "N01a"}, "..."]
  }
}
```

Offsets are character positions in the text you sent, so `text[start:end]` always gives back the token, sentence or entity. Errors share one shape:

```json
{"error": {"code": "unsupported_task_language", "message": "Task 'pos' is not available for the language English (en). Supported languages: af, nr, nso, ss, st, tn, ts, ve, xh, zu."}}
```

| Status | When |
| --- | --- |
| `400` | Unknown language or task, unsupported combination, or `auto` could not detect a language |
| `422` | Malformed request (empty text, no tasks, text over 5000 characters) |
| `503` | ctextcore failed or is unavailable |

## Demo page

Open `http://localhost:8000/` after starting the server. Type or pick a sample sentence (isiZulu, isiXhosa, Setswana or Sesotho), choose a language or **Auto detect**, tick the tasks and press **Analyse**. Tokens appear as chips coloured by part of speech group, named entities are highlighted in the text, and the raw JSON is one click away. Tasks that a language does not support are struck through. The page is a single static HTML file with no framework and works on small screens.

## How to run

You need Python 3.11+ and, for the real engine, Java (OpenJDK 17 or later, as the ctextcore README asks).

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Start the service with ctextcore (checks for Java first)
python -m mzansi_lang            # http://127.0.0.1:8000

# Or try it without Java, using the rule based FakeEngine
MZANSI_ENGINE=fake python -m mzansi_lang
```

If Java is missing, the service refuses to start and explains how to fix it. The first request for a language starts ctextcore's Java server and may download models, so it takes longer than later requests.

### Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `MZANSI_ENGINE` | `ctextcore` | `ctextcore` or `fake` |
| `MZANSI_CTEXTCORE_MEMORY` | `4G` | Java heap size for ctextcore |
| `MZANSI_CTEXTCORE_PORT` | `8079` | Local port for ctextcore's Java server |

### Docker

The image installs Java 17 and is built for `linux/amd64`, which is also where ctextcore's entity recogniser works (see the notes below).

```bash
docker build -t mzansi-language-service .
docker run -p 8000:8000 -v mzansi-models:/models mzansi-language-service
```

The volume keeps downloaded models between restarts.

### Tests

```bash
pytest                    # fast suite: unit and API tests with FakeEngine, no Java needed
pytest -m integration     # real ctextcore: needs Java 17+, downloads isiZulu models on first run
```

* **Unit tests** cover the service layer, task registry, model cache, ctextcore JSON parser and Java check. The parser tests use JSON recorded from real ctextcore runs.
* **API tests** use FastAPI's `TestClient` with `FakeEngine` injected, including every 400 path and the 503 path.
* **Integration tests** are marked `@pytest.mark.integration` and are skipped automatically when Java is not installed.
* **One contract, two engines.** `tests/engine_contract.py` defines what every `LanguageEngine` must do. The same test class runs against `FakeEngine` in the fast suite and against `CtextcoreEngine` in the integration suite.

## Architecture

```mermaid
flowchart LR
    Page["Demo page<br/>static/index.html"] -->|JSON over HTTP| Routes

    subgraph API["api/"]
        Routes["routes.py"] --> Deps["dependencies.py"]
        Errors["errors.py<br/>domain errors to 400 / 503"]
    end

    Deps --> Service["service.py<br/>LanguageService"]
    Service --> Registry["tasks/<br/>TaskRegistry + Task classes"]
    Service --> Engine["engines/base.py<br/>LanguageEngine + protocols"]
    Registry -->|narrow protocols| Engine

    Factory["engines/factory.py<br/>MZANSI_ENGINE"] --> Ctext & Fake
    Engine -.-> Ctext["CtextcoreEngine"]
    Engine -.-> Fake["FakeEngine"]

    Ctext --> Cache["model_cache.py<br/>ModelCache"]
    Ctext --> Parser["ctextcore_parser.py"]
    Ctext --> Java["java.py<br/>Java check"]
    Ctext --> Lib[("ctextcore<br/>Java server")]
```

A request flows: route, then service (validation and orchestration), then task, then engine. The service and tasks only see the abstractions in `engines/base.py` and the plain types in `domain.py`; they never import FastAPI or ctextcore.

```
mzansi_lang/
  main.py                 app factory: wires settings, engine, registry, routes
  config.py               settings from environment variables
  domain.py               plain dataclasses (Token, Sentence, Entity, ...) and errors
  languages.py            language catalogue and support matrix
  schemas.py              Pydantic request and response models
  service.py              LanguageService: validation and orchestration
  api/                    routes, dependencies, error handlers
  tasks/                  Task base class, TaskRegistry, built in tasks
  engines/                LanguageEngine ABC, protocols, CtextcoreEngine, FakeEngine,
                          model cache, ctextcore JSON parser, Java check, factory
  static/index.html       demo page
```

### SOLID, file by file

| Principle | Where | How |
| --- | --- | --- |
| Single responsibility | `api/routes.py`, `service.py`, `engines/ctextcore_engine.py`, `engines/model_cache.py`, `engines/ctextcore_parser.py`, `schemas.py` | Routes handle HTTP, the service holds the rules, the adapter talks to ctextcore, the cache manages model downloads, the parser translates ctextcore JSON, schemas define the wire format. |
| Open/closed | `tasks/base.py`, `tasks/builtin.py` | Each task is a class registered with `@default_registry.register`. A new task needs a new class and nothing else; `/tasks`, `/languages` and the demo page pick it up. `tests/test_registry.py` adds one to prove it. |
| Liskov substitution | `engines/base.py`, `engines/fake.py`, `engines/ctextcore_engine.py`, `tests/engine_contract.py` | `CtextcoreEngine` and `FakeEngine` both extend `LanguageEngine` and pass the same contract tests, so either can be used anywhere. |
| Interface segregation | `engines/base.py`, `tasks/builtin.py` | Small protocols (`Tokeniser`, `SentenceSplitter`, `PosTagger`, `EntityRecogniser`, `LanguageIdentifier`, `CapabilityProvider`). Each task asks only for the one it uses. |
| Dependency inversion | `api/dependencies.py`, `main.py`, `engines/factory.py`, `service.py` | Routes depend on `LanguageService`, which depends on the `LanguageEngine` abstraction. The concrete engine is chosen by `MZANSI_ENGINE` in the factory and injected through FastAPI dependencies; tests inject `FakeEngine` instead. |

## Notes on ctextcore

These came from reading the ctextcore 1.0.1 source and running it, and shaped the adapter:

* **Models must be present before processing.** When a model is missing, `CCore.process_text` stops and asks a yes or no question on standard input, which would hang a web server. `ModelCache` makes sure each model is downloaded (once, with a lock per model) before any call.
* **`CCore.get_available_languages(tech)` raises `AttributeError`** in 1.0.1, so the adapter reads `list_available_techs()` instead.
* **The JSON shape varies.** Paragraphs, sentences and tokens are each a dict when there is one and a list when there are several, and offsets restart on every line. `ctextcore_parser.py` normalises this and returns absolute offsets.
* **Language identification needs a language argument** even though the result does not depend on it, and it returns names such as `Tshivenḓa` rather than codes. The adapter passes a placeholder and maps names back to codes.
* **Java 17 or later.** The ctextcore README asks for OpenJDK 17, so the startup check uses 17.
* **Named entity recognition needs an x86_64 native library** (CRF++). On Apple Silicon Macs it fails to load, and the API returns a `503` that says so. It works on x86_64 Linux and in the Docker image. All other tasks work natively on Apple Silicon.
* Calls into ctextcore are serialised, because its client starts and shares one local Java server.

## Credits and licence

Built on **[ctextcore](https://github.com/ctextdev/ctextcore)** by the Centre for Text Technology (CTexT), North-West University, released under the Apache License 2.0. All language models and the core technologies are their work; this project only provides a web service and demo around them.

This is an independent portfolio project. It is not an official product of North-West University or the South African Centre for Digital Language Resources, and it does not use their logos.
