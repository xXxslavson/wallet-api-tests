# Wallet API Tests

[![tests](https://github.com/xXxslavson/wallet-api-tests/actions/workflows/tests.yml/badge.svg)](https://github.com/xXxslavson/wallet-api-tests/actions/workflows/tests.yml)

API test framework for a crypto wallets service (FastAPI + PostgreSQL), built as a QA automation
portfolio project. The service under test lives in the same repository and runs in Docker, so the
whole suite is reproducible on a clean machine with a few commands.

## Stack

- **Tests:** pytest · requests · pydantic · psycopg2 · Allure
- **Service under test:** FastAPI · SQLAlchemy · PostgreSQL
- **Infrastructure:** Docker Compose · GitHub Actions · GitLab CI · ruff

## What's covered

18 tests over 4 endpoints:

| Endpoint | Checks |
|---|---|
| `POST /wallet` | Creation with typical and boundary data (balance `0`, address of 1 and 128 chars, network of 2 chars); every field verified in the DB. 7 negative cases → `422` with the exact `loc` and `type` of the error, and no row written to the DB |
| `GET /wallet/{id}` | Round trip (created via API → read via API); reading a wallet inserted directly into the DB; `404` for a missing id |
| `GET /wallets?network=` | The filter returns exactly the wallets of the requested network |
| `DELETE /wallet/{id}` | `200`, then `404` on a repeated delete; the row is gone from the DB |

Every response body is validated against a strict Pydantic contract: types, required fields and
no unexpected fields. Error bodies (`404`, `422`) have contracts too.

## Project structure

```
app/                    service under test (FastAPI + SQLAlchemy), built into a Docker image
tests/
├── clients/wallets.py  HTTP client: the only place that knows URLs; adds Allure steps and attachments
├── models/wallet.py    response contracts: wallet, 404 and 422 error bodies
├── conftest.py         config from env, fixtures (API readiness, DB, data factories, cleanup), auto-marking
└── test_*.py           tests grouped by endpoint
docker-compose.yml      api + postgres with a healthcheck
.github/workflows/      GitHub Actions pipeline
.gitlab-ci.yml          GitLab CI pipeline
```

## Quick start

Requirements: Docker with Compose v2, Python 3.13.

```bash
git clone https://github.com/xXxslavson/wallet-api-tests.git
cd wallet-api-tests
cp .env.example .env            # local defaults, work out of the box
docker compose up -d --build    # API on :8000, PostgreSQL on :5433

python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

pytest
```

Expected result: `17 passed, 1 xfailed` (see [Known issues](#known-issues)).

## Running subsets

```bash
pytest -m smoke       # 4 tests: the main scenario of every endpoint
pytest -m "not db"    # tests that need no direct DB access
```

Markers are registered in `pytest.ini`; `--strict-markers` turns a typo in a marker into an error.
The `db` marker is not set by hand: a hook in `conftest.py` adds it to every test that depends on
the DB, including indirectly through other fixtures.

## Allure report

```bash
pytest --alluredir=allure-results --clean-alluredir
allure serve allure-results
```

Every HTTP call is a separate step with the request body, the final URL and the response attached.
The Environment block shows the base URL, Python version, commit and branch.

In CI, raw results are uploaded as the `allure-results` artifact on every run, passed or failed:
download it from the run page and open it with `allure serve`.

## CI

Both pipelines run lint (`ruff check`, `ruff format --check`) and the test suite as parallel jobs.
Tests run against the service started with `docker compose` from the same commit.

- **GitHub Actions** (`.github/workflows/tests.yml`): on push to `main` and on pull requests;
  Markdown-only changes are skipped; a new run cancels the outdated one; container logs are printed
  on failure.
- **GitLab CI** (`.gitlab-ci.yml`): the test job uses Docker-in-Docker, so the tests reach the
  service via the `docker` host, set through CI variables with no code changes. The job runs only
  when code, tests or configuration change. JUnit results feed the pipeline Tests tab; container
  logs are saved as an artifact. Runs on a self-hosted project runner.

## Design decisions

- **Independent contracts.** Test models are written from the API contract, not imported from the
  service: if the response changes, the test catches it instead of changing along with it.
  `strict=True` forbids silent type coercion, `extra="forbid"` catches leaked fields.
- **Transport separated from checks.** `WalletsClient` only sends requests and returns raw responses:
  negative tests need `404` and `422`, so the client never raises or asserts.
- **Arrange through the DB for read tests.** GET tests can seed data with `INSERT ... RETURNING`,
  so a broken POST does not fail them, and the oracle is the DB rather than another response of the
  same service.
- **Isolation and cleanup.** Each test gets a unique network and everything created in it is removed
  in teardown; data created outside that network is tracked by id (`created_ids`) and deleted
  whatever the test outcome.
- **One invalid field at a time.** Negative cases start from a valid payload and break exactly one
  field; assertions check `loc` and `type`, not only the status code. A sentinel distinguishes
  a missing field from `null`.
- **Boundaries from both sides.** Tightening `ge=0` to `gt=0` is caught only by the positive case
  `balance = 0`, loosening it only by the negative `-0.01`. Both were verified with mutations.
- **Configuration only from the environment.** No fallback values: a missing variable fails the run
  before the first test. CI overrides `.env` through environment variables. A session fixture waits
  for the API instead of failing every test with the same connection error.
- **`xfail` for undefined behavior.** When the expected behavior is not specified, the test asserts
  the desired outcome, is marked `xfail(strict=True)` with the reason, and the question goes to the
  team. An unexpected pass fails the run, so the mark cannot be forgotten.

## Known issues

- `GET /wallet/{id}` returns `500` for a wallet whose `balance` is `NULL` in the DB: the column is
  nullable, the response model is not. The expected behavior (a `NOT NULL` constraint, a default of
  `0`, or a nullable field in the contract) is not defined, so the test is marked `xfail`.
