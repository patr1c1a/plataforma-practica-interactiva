# AI Error Explainer: Implementation Plan

## Goal

Add an optional, beginner-friendly error explainer to the **web** coding workflow. After a learner runs an exercise, they can ask for a Spanish explanation of the displayed error: what the message says, what likely happened, the Python concept involved, and one small clue to investigate. It should teach without supplying a complete solution, preserve the existing free service, and fail gracefully when AI is unavailable.

The offline downloadable exercises remain unchanged and continue to work without network access.

## Repository findings

- The web app is FastAPI (`web/main.py`) with exercise routes in `web/app/routers/exercises.py` and services in `web/app/services/`.
- The exercise page is `web/templates/fragments/exercise_detail.html`. Its CodeMirror editor submits code to `POST /exercises/{category}/{function_name}/run` using HTMX; the result is swapped into `#result`.
- `web/app/services/execution.py` returns structured status (`syntax_error`, `runtime_error`, `fail`, `timeout`, `pass`, or `error`), failed cases, and sanitized/truncated user-facing output. `web/templates/fragments/execution_result.html` displays those results and details.
- `web/static/js/app.js` initializes the editor and handles HTMX lifecycle events. UI changes should work after HTMX swaps/history restoration as well as initial page load.
- Existing run protections in `exercises.py` are in-memory, per-client rate/cooldown and concurrency limits. `main.py` also limits `/run` request bodies. These controls protect execution requests only; the explainer needs its own budget and concurrency controls.
- `requirements.txt` currently contains only the FastAPI/web stack. There is no AI SDK, persistence layer, or app database. The default CSP allows same-origin connections (`connect-src 'self'`).
- Docker is used for the local execution sandbox by default, but the README describes a public no-Docker deployment configuration. Keep the AI integration in the web process and do not require a new container/service for the first version.
- No Render configuration or cron-job setup was found in the repository. The deploy environment and its current resource limits therefore need to be confirmed during implementation.

## Product behavior and scope

1. Show **Explain this error** only when a run has a useful error (`syntax_error`, `runtime_error`, `fail`, `timeout`, or a relevant execution error). Do not call AI automatically and do not call it for passing tests.
2. Make the learner explicitly request an explanation. Before sending, show a short notice that the error/output and exercise context will be sent to the configured AI provider. Never send unrelated data, secrets, IPs, or the full test suite.
3. Return the explanation in the current page, near the matching result, with loading, success, unavailable/limited, and retry states. Render returned text as escaped text/Markdown-safe content; never inject raw provider HTML.
4. Keep explanations instructional: interpret the message, describe the likely failure and relevant concept, then offer a nudge or a question. Do not write the exercise solution or disclose hidden tests.
5. Initial language can follow the existing Spanish-first interface. Decide whether to support English in the first release based on the app's language selection (none was found during this review).
6. AI is optional: if disabled or unconfigured, the core platform still runs normally and the explainer is hidden or clearly unavailable.

## Provider and cost policy

Use a provider adapter so provider-specific HTTP/auth/response handling stays out of routes. Google Gemini is a candidate because the project owner is considering its no-cost quota, but **do not assume a permanent free tier**: model availability, free quotas, eligible regions, data terms, and rate limits can change. Before implementation, verify current official provider documentation and choose an exact supported model and API method. Record the checked date and required account/region conditions in deployment notes.

Do not promise zero cost based solely on provider-side free quotas. Use a provider key with a hard spending/quota cap where the provider offers one, and design the app-side controls below as an independent ceiling. Keep the secret in Render environment variables, never in templates, JavaScript, repository files, or logs. Avoid logging prompts/responses or the key.

## Proposed architecture

- Add a dedicated router endpoint, for example `POST /exercises/{category}/{function_name}/explain`, returning a small JSON response (or an HTMX fragment if that best fits the current UI). Keep it separate from `/run`; do not couple AI availability to code execution.
- Add an `error_explainer` service that accepts validated, bounded context and calls a provider adapter through an HTTP client with explicit connect/read timeouts, bounded response size, and normalized errors. Prefer the standard library/HTTPX already in `requirements.txt` unless the provider integration makes a maintained SDK clearly worthwhile.
- Send only: validated exercise/category identifiers, known exercise description/signature if useful, result status, a clipped sanitized error/output, and optionally the learner's current code (see privacy decision below). Do not send code by default unless the user explicitly opts in; many useful messages can be explained from the error alone. If code is sent, make that visible in the consent notice and bound its size.
- Add a prompt that treats all user code/output as untrusted data, asks for concise beginner-level explanation, forbids full solutions, and requires a bounded structured response (for example `meaning`, `likely_cause`, `concept`, `hint`). Validate the response shape and lengths server-side; do not trust prompt instructions as a security boundary.
- Add a dedicated in-memory limiter for explain requests (per-client/IP window and cooldown), maximum concurrent provider calls, input/output/token bounds, and an optional daily global request budget. Return friendly 429/503 responses. Since Render instances may restart or scale and in-memory controls reset per process, document that these controls limit casual abuse but are not a hard billing cap; provider quota/caps are still required.
- Add environment configuration such as `ERROR_EXPLAINER_ENABLED` (default false), provider/model, API key, timeout, per-client limits, max concurrent calls, input/output bounds, and optional global budget. Validate configuration at startup or fail closed with a clear disabled state. Never expose secret values in errors.
- Add an operational kill switch through the enable flag, consistent with the existing `EXECUTION_ENABLED` pattern.

## Privacy and data decisions to make during implementation

- Default to **not sending submitted code**; send only the sanitized displayed error and exercise context. If code materially improves explanations, add a clear opt-in for that individual request and disclose exactly what is sent.
- Explain that third-party AI receives submitted context and link to provider data-handling terms/privacy details.
- Set short provider retention/training controls where available and appropriate; do not claim a setting exists without verifying it for the selected API/account.
- Avoid storing prompts, code, or responses in an application database in the initial feature.

## Step-by-step delivery

### Step 1 — Confirm provider and limits

- Check current official Google AI/Gemini API documentation for free-tier availability for the intended model/API, request/token quotas, supported region, data use, and key restrictions.
- Decide the app's default request budget and whether the provider offers a hard spend/quota cap. Treat free-tier changes as an operational dependency.
- Decide whether the endpoint uses JSON or an HTMX fragment and whether code may be sent (recommended initial default: no).

**Done when:** an exact provider/model/API choice and the deployment limits are written down, with no assumption that a third-party free tier is immutable.

### Step 2 — Add service and configuration

- Implement provider-neutral request/response types and the provider adapter in `web/app/services/`.
- Add fail-closed environment configuration and bounded input/output/timeouts.
- Build and validate the instructional prompt/structured response. Strip or clip control characters and untrusted output as appropriate.
- Normalize provider timeout, quota, auth/configuration, and malformed-response errors without leaking secrets or raw provider bodies.

**Done when:** service behavior can be exercised with a mocked HTTP client and disabled/unconfigured AI does not affect normal app startup or run requests.

### Step 3 — Add endpoint and abuse controls

- Add a dedicated route, validate identifiers and statuses, and fetch exercise metadata server-side instead of trusting client-supplied descriptions.
- Add independent per-client rate/cooldown and concurrency guards, plus configured global budget if selected.
- Ensure forwarded IP headers are trusted only under the existing trusted-proxy policy. Consider extracting shared limiter mechanics only if it stays simple and does not change `/run` behavior.
- Bound the request body and reject unsupported/pass statuses before contacting the provider.
- Return stable user-facing errors for disabled, rate-limited, overloaded, timed-out, quota-exhausted, and provider-failure cases.

**Done when:** invalid, passing, oversized, disabled, and over-limit requests do not call the provider; a valid request makes at most one bounded provider call.

### Step 4 — Add browser UI

- Extend `execution_result.html` with an explainer action and result container for eligible statuses.
- Wire the action into HTMX or `app.js`, ensuring it uses the latest result and handles swaps/history navigation.
- Add clear loading/retry/unavailable states, disclosure of sent context, accessible labels/live status, and escaped output.
- Keep the feature hidden or explicitly disabled if not configured; maintain the current same-origin CSP if using same-origin server requests.

**Done when:** errors can be explained on demand on the same page, a passing run has no explainer action, and UI failures leave ordinary run results intact.

### Step 5 — Tests and security review

Add focused automated coverage (the repo's tests use `unittest` and FastAPI `TestClient`) for:

- prompt/context bounds and response schema validation;
- no provider call for disabled, passing, invalid, or oversized requests;
- timeout, provider quota, malformed response, and generic provider failure handling;
- per-client and concurrent-request limits;
- no API key or raw provider error in the response/logged output;
- escaped rendering and UI eligibility for each result status;
- existing `/run` behavior and proxy trust remain unchanged.

Do not send actual learner code/output to a live provider in unit tests; mock the provider transport.

**Done when:** focused unit tests pass locally and existing execution/security behavior shows no regression.

### Step 6 — Deploy safely and observe

- Add the key and configuration only in Render environment settings; do not commit secrets.
- Deploy with `ERROR_EXPLAINER_ENABLED=false`, verify health and existing execution, then enable with conservative limits.
- Check provider usage/quota and Render logs/metrics after a small manual trial. Keep the kill switch documented and easy to use.
- Update README with optional setup, privacy disclosure, current provider/model/free quota caveat (with check date), and failure behavior. Keep offline instructions independent of AI.

**Done when:** the production feature is confirmed enabled within provider quotas, kill switch is verified, and platform use remains available without AI.

## Initial release exclusions

- No automatic AI calls after every test run.
- No AI in the offline download.
- No user accounts, stored conversations, or database in the first version.
- No AI-generated code patch or automatic editor changes.
- No promise that a provider's no-cost tier will always exist or cover unlimited use.

## Main repository touchpoints

- `web/app/routers/exercises.py` — new explainer route and limits (or a focused new router).
- `web/app/services/` — explainer orchestration and provider adapter.
- `web/main.py` — router registration and, if needed, request-body middleware.
- `web/templates/fragments/execution_result.html` — action/result UI.
- `web/static/js/app.js` — event handling if not handled directly by HTMX.
- `requirements.txt` — only if a new provider dependency is justified.
- `web/tests/` — mocked endpoint/service/security tests.
- `README.md` — optional feature configuration and privacy/operations documentation.

## Risks to keep visible

- Provider free quotas and data handling are changeable; verify before launch and use provider-side caps where available.
- Per-process in-memory limits reset on restart and do not coordinate multiple instances. They supplement rather than replace provider quota controls.
- Any code or output sent to a third party may contain personal data or copied secrets. Minimize context and make transmission explicit.
- LLM explanations can be wrong or overly revealing. Keep them advisory, concise, bounded, and focused on concepts rather than solutions.
- Public execution already uses local mode on the no-Docker hosting path described in the README. The explainer adds an external API call and must not broaden code execution permissions or expose the API key to the execution subprocess.
