# InterviewIQ

InterviewIQ is a Streamlit application for interview practice. Candidates can
upload a resume, practice with typed answers or a Beyond Presence video avatar,
and receive an AI-generated scorecard.

## Technology and architecture

- **Streamlit** serves the interface and runs the Python application.
- **Groq** generates interview questions, follow-ups, and scorecards.
- **Beyond Presence** provides the optional video interviewer and transcript.
- **Qdrant** stores accounts and signed-in interview records. Local development
  can use a Qdrant Docker container; hosted deployments should use Qdrant Cloud.
- **pypdf** and **python-docx** extract PDF and DOCX resume text in memory.

`app.py` is the Streamlit entry point and screen router. Provider and persistence
logic lives in `backend/services/`; configuration and provider error handling
live in `backend/core/`. There is no FastAPI service and Docker is not used to
host the application.

Guest/demo interview data remains in Streamlit session memory. Signed-in account
records, answers, and completed scorecards are persisted to Qdrant. Uploaded
resume files and extracted resume text are not persisted by the application.
Resume uploads are limited to 5 MB.

## Requirements

- Python **3.11** is the tested local runtime (Python 3.11.9 was used for this
  preparation). Select Python 3.11 for Community Cloud so it matches the tested
  runtime.
- The runtime dependencies are listed in `requirements.txt`: Streamlit, Groq,
  Qdrant Client, Requests, python-dotenv, pypdf, and python-docx.
- `pytest` is used for local tests and is not a runtime dependency.

Dependencies currently use lower bounds rather than exact pins. They were not
changed in this deployment-preparation phase. Before a production release,
test any dependency upgrades in a separate change.

## Configuration and secrets

`backend/core/config.py` loads a root `.env` for local development. Environment
variables take precedence over Streamlit secrets. `get_secret()` continues to
support both `BEYOND_PRESENCE_API_KEY` and the legacy `BEY_API_KEY` name.
`QDRANT_URL` and `QDRANT_API_KEY` are read as settings/secrets as appropriate.
The local Qdrant URL defaults to `http://localhost:6333`; Qdrant Cloud requires
the cluster URL and database API key.

Required settings:

| Name | Used for |
| --- | --- |
| `GROQ_API_KEY` | Groq question generation, follow-ups, and scoring; create a key at [Groq API Keys](https://console.groq.com/keys) |
| `BEYOND_PRESENCE_API_KEY` | Beyond Presence video interview and transcript operations |
| `QDRANT_URL` | Local Qdrant or Qdrant Cloud endpoint |
| `QDRANT_API_KEY` | Qdrant Cloud database authentication; create it from the cluster details/API Keys page; may be blank for unauthenticated local Qdrant |
| `BEY_API_KEY` | Legacy alias accepted in place of `BEYOND_PRESENCE_API_KEY` |

For local development, copy `.env.example` to `.env` and replace the
placeholders. Keep `.env` out of Git. `.env.example` is a template and contains
no credentials. For Streamlit Community Cloud, configure secrets in the app's
**Advanced settings** or **Settings > Secrets**; do not upload `.env`.

The Cloud secrets use TOML syntax:

```toml
GROQ_API_KEY = "replace-with-your-Groq-key"
BEYOND_PRESENCE_API_KEY = "replace-with-your-Beyond-Presence-key"
QDRANT_URL = "paste-the-HTTPS-endpoint-from-Qdrant-Cloud"
QDRANT_API_KEY = "replace-with-your-Qdrant-database-key"
```

Do not paste real keys into source files, README examples, screenshots, issue
reports, or logs. If a key is exposed, revoke it with its provider and replace
it in the deployment secrets.

## Local development

Run these commands from the repository root. Docker is needed only for a local
Qdrant database; it does not run InterviewIQ.

1. Start Docker Desktop, then start Qdrant:

   ```powershell
   docker run -d --name interviewiq-qdrant `
     -p 6333:6333 -p 6334:6334 `
     -v interviewiq-qdrant-data:/qdrant/storage `
     qdrant/qdrant
   ```

   If the named container already exists, use
   `docker start interviewiq-qdrant`. The local `.env.example` points to
   `http://localhost:6333`.

2. Create and activate a Python 3.11 virtual environment, then install runtime
   dependencies:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. Configure local credentials:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` with the required provider keys. `QDRANT_API_KEY` can remain
   blank for a local container without authentication.

4. Start Streamlit:

   ```powershell
   streamlit run app.py
   ```

To confirm the local Qdrant HTTP endpoint is responding, use:

```powershell
Invoke-RestMethod -Uri http://localhost:6333/collections
```

This checks the local database endpoint only; it does not verify Groq or Beyond
Presence credentials.

## Qdrant Cloud production setup

1. Create a Qdrant Cloud account and cluster in the
   [Qdrant Cloud Console](https://cloud.qdrant.io/). Follow Qdrant's
   [Getting Started](https://qdrant.tech/documentation/cloud/getting-started/)
   guide.
2. Copy the cluster's HTTPS URL from its details page and create/copy a
   database API key. Use the values exactly as provided; do not construct an
   endpoint from a guessed hostname.
3. Add `QDRANT_URL` and `QDRANT_API_KEY` to the Streamlit Cloud secrets along
   with the Groq and Beyond Presence keys.
4. Inspect the cluster's collection list and each collection's payload indexes
   in the Qdrant Cloud Console before using it. The current application is
   vectorless: it creates collections with `vectors_config={}`, so there is no
   vector dimension to configure. Do not delete, recreate, or alter existing
   production collections to make them match this description; stop and review
   any mismatch first.
5. To perform a read-only connectivity/listing check from a configured local
   environment, use the Qdrant client:

   ```python
   from qdrant_client import QdrantClient
   from backend.core.config import get_secret, get_setting

   client = QdrantClient(
       url=get_setting("QDRANT_URL", "http://localhost:6333"),
       api_key=get_secret("QDRANT_API_KEY"),
       timeout=5,
   )
   print([item.name for item in client.get_collections().collections])
   ```

   This only lists collections, but do not run it against production unless
   you are authorized to connect to that cluster.

### Existing collection behavior to review

The current `auth_service.py` expects these vectorless collections:

- `interviewiq_accounts`: `email` payload index (`keyword`).
- `interviewiq_interviews`: `user_id`, `guest_session_id`, and
  `interview_status` payload indexes (`keyword`), plus `created_at` (`integer`).

The service checks collection/index presence. If a collection is missing, it
creates it; if an expected payload index is missing, it adds that index. It
does not delete or recreate existing collections. Therefore, before connecting
to a production cluster, review and approve this existing initialization
behavior and verify the collections/indexes manually. Do not connect existing
production data without the owner's approval.

## Streamlit Community Cloud deployment

The repository layout already has the required root-level entry point,
dependency file, and Streamlit configuration:

- Entry point: `app.py`
- Dependencies: `requirements.txt`
- Streamlit configuration: `.streamlit/config.toml`

Deployment checklist:

1. Push the application source, `requirements.txt`, and `.streamlit/config.toml`
   to a GitHub repository accessible to your Streamlit Community Cloud account.
2. Check that `.env` and `.streamlit/secrets.toml` are not in the repository.
   The `.gitignore` excludes those files and local `.env.*` variants while
   allowing `.env.example`.
3. Open [share.streamlit.io](https://share.streamlit.io/), choose **Create
   app**, and select the repository, branch, and root `app.py` entry point.
4. In **Advanced settings**, choose Python 3.11 to match local testing, and
   paste the TOML secrets shown above. Save and deploy.
5. Read the Community Cloud build logs. Once the app starts, verify the
   configured service keys and account persistence using non-production test
   data before sharing the application.
6. To change secrets later, open the app's settings and update its **Secrets**
   field. Never commit secrets to GitHub.

The current `.streamlit/config.toml` sets the existing dark theme and
`server.maxUploadSize = 5`. It is in the location Streamlit Community Cloud
expects, and no change is needed for this deployment.

Official deployment references:

- [Deploy on Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
- [Community Cloud secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
- [Community Cloud dependency files](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
- [Qdrant Cloud](https://qdrant.tech/documentation/cloud/)
- [Qdrant Cloud authentication](https://qdrant.tech/documentation/cloud/authentication/)

## Tests

Install `pytest` separately in a development environment if it is not already
available, then run:

```powershell
python -m pip install pytest
python -m pytest -q
```

Provider and Qdrant unit tests mock remote calls; a passing test suite does not
verify credentials or live provider connectivity.

## Troubleshooting

- **A required key is missing:** add the exact key name shown by the error to
  local `.env` or Streamlit Cloud secrets. Beyond Presence also accepts the
  legacy `BEY_API_KEY`.
- **Groq question/scoring errors:** confirm `GROQ_API_KEY`, then inspect the
  provider account's key, permissions, rate limits, and quota.
- **Video setup or transcript errors:** confirm `BEYOND_PRESENCE_API_KEY` (or
  `BEY_API_KEY`) and review Beyond Presence service/account status.
- **Interview storage unavailable:** check that `QDRANT_URL` is the cluster's
  exact HTTPS endpoint and `QDRANT_API_KEY` belongs to that cluster. For local
  use, verify that the Qdrant container is running and port 6333 is reachable.
- **Community Cloud dependency/build error:** confirm the repository contains
  root `requirements.txt`, `app.py`, and `.streamlit/config.toml`; select the
  same Python version used in local testing and review the Cloud build logs.
- **Resume rejected:** only PDF and DOCX files up to 5 MB are accepted; scanned,
  empty, corrupted, or password-protected PDFs may not provide usable text.

## Known limitations and verification status

1. Fresh-browser active-interview recovery is unsupported without persisted
   session identity.
2. The `app.py` status-check fallback remains unchanged. A strict
   terminated-interview guarantee during Qdrant outages is not established.
3. Provider and Qdrant automated tests use mocks; live integration behavior has
   not been fully verified.
4. Encrypted-PDF handling and Beyond Presence live retry behavior have not been
   verified against real providers.

The deployment instructions do not mean that cloud resources have been
created, credentials have been tested, or a live deployment has been run.
