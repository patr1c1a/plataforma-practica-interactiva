# AI Error Explainer: Implementation Plan

## Goal

Add an optional, beginner-friendly error explainer to the **web** coding workflow. After a learner runs an exercise, they can ask for a Spanish explanation of the displayed error: what the message says, what likely happened, the Python concept involved, and one small clue to investigate. It should teach without supplying a complete solution, preserve the existing free service, and fail gracefully when AI is unavailable.

The offline downloadable exercises remain unchanged and continue to work without network access.

## Repository details

- The web app is FastAPI (`web/main.py`) with exercise routes in `web/app/routers/exercises.py` and services in `web/app/services/`.
- The exercise page is `web/templates/fragments/exercise_detail.html`. Its CodeMirror editor submits code to `POST /exercises/{category}/{function_name}/run` using HTMX; the result is swapped into `#result`.
- `web/app/services/execution.py` returns structured status (`syntax_error`, `runtime_error`, `fail`, `timeout`, `pass`, or `error`), failed cases, and sanitized/truncated user-facing output. `web/templates/fragments/execution_result.html` displays those results and details.
- `web/static/js/app.js` initializes the editor and handles HTMX lifecycle events. UI changes should work after HTMX swaps/history restoration as well as initial page load.
- Existing run protections in `exercises.py` are in-memory, per-client rate/cooldown and concurrency limits. `main.py` also limits `/run` request bodies. These controls protect execution requests only; the explainer needs its own budget and concurrency controls.
- `requirements.txt` currently contains only the FastAPI/web stack. There is no AI SDK, persistence layer, or app database. The default CSP allows same-origin connections (`connect-src 'self'`).
- Docker is used for the local execution sandbox by default, but the README describes a public no-Docker deployment configuration. Keep explainer orchestration and provider validation in the web process; add one small Cloudflare Worker and Durable Object only for the shared daily Neurons budget counter.
- Project runs in Render using a free plan. An external cron-job keeps the instance alive.

## Product behavior and scope

1. Show **Explain this error** only for failures positively classified by the execution service as learner-caused. In the initial implementation, only parser-produced `syntax_error` results are eligible. Add explicit result metadata such as `error_origin` (`learner`, `test`, `sandbox`, `platform`) and `explanation_eligible`; do not infer eligibility from `status` alone. Add runtime and assertion failures only after the execution service can attribute them from structured runner/test results, not by searching combined output. Exclude import/setup failures, blocked-code policy errors, sandbox/configuration/launch failures, generic `error`, and all `timeout` results. Do not call AI automatically or for passing tests.
2. Make the learner explicitly request an explanation and select a consent checkbox displayed beside the explain button. Use brief, general checkbox text: “I agree to send information to the server to explain this error.” Do not open a separate dialog. The endpoint must reject requests without explicit consent.
3. Return the explanation in the current page, near the matching result, with loading, success, unavailable/limited, and retry states. Render returned text as escaped text/Markdown-safe content; never inject raw provider HTML.
4. Keep explanations instructional: interpret the message, describe the likely failure and relevant concept, then offer a nudge or a question. Do not write the exercise solution or disclose hidden tests.
5. Initial language should follow the existing Spanish-first interface. No language selector is planned for future releases so the whole application will continue showing a Spanish user-facing interface.
6. AI is optional: if disabled or unconfigured, the core platform still runs normally and the explainer is hidden or clearly unavailable.

## Provider and cost decision

**Selected provider:** Call Cloudflare Workers AI's REST API from the existing FastAPI service on Render, using model `@cf/meta/llama-3.3-70b-instruct-fp8-fast` and Workers AI JSON Mode with the Pydantic response model's JSON Schema. Validate returned content with `model_validate_json`. Keep the AI call server-to-server; do not expose Cloudflare credentials in the browser. [REST API example](https://developers.cloudflare.com/workers-ai/models/llama-3.3-70b-instruct-fp8-fast/), [Workers AI JSON Mode](https://developers.cloudflare.com/workers-ai/features/json-mode/).

**Strict free-tier ceiling:** use a Cloudflare Workers **Free** plan only. Cloudflare documents 10,000 Neurons per day total for Workers AI on Free; treat this as a shared account allocation across all Workers AI usage, not 10,000 per project. Existing Workers in other projects do not consume AI Neurons unless they also call Workers AI. Check the Cloudflare AI usage dashboard for existing and current consumption. Ordinary Workers Free request/CPU quotas are separate. Further Workers AI operations fail after the Free allocation; the Paid plan bills usage above it. Do not upgrade to Paid or configure a paid fallback. When the free daily allocation is exhausted, return a quota/unavailable state and stop. [Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/).

Cloudflare states that standard stateless Workers AI inference is not retained after processing and customer content is not used to train models. Do not enable stateful features, content logging, or caching. Cloudflare also notes that hosted models have their own licenses and acceptable-use terms. Before launch, review the current Cloudflare self-serve agreement and Meta Llama license/use policy for the selected model; the platform owner must have legal authority to accept them. Do not add age verification to the platform. If the selected model/Cloudflare terms prove incompatible with the site's audience, keep the AI feature off and revise the provider choice rather than routing around the restriction. [Workers AI data usage](https://developers.cloudflare.com/workers-ai/platform/data-usage/).

Keep the Cloudflare account ID, API token, and quota-guard shared secret in server-side environment settings, never in templates, JavaScript, the repository, logs, or the execution subprocess. Record the provider check date and re-check terms/model availability before launch.

## Proposed architecture

- Add a dedicated JSON endpoint `POST /exercises/{category}/{function_name}/explain`; do not return an HTMX fragment. Keep it separate from `/run`; do not couple AI availability to code execution. The strict Pydantic request model (`extra="forbid"`) contains `run_id`, a signed `result_context` token, `source_code` (maximum 10,000 characters), and `consent` as a boolean. After parsing the request, the route must return `403` if consent is missing or false. Do not accept client-authored error text, status, or exercise description.
- Have `/run` assign a fresh random `run_id` and, only for eligible results, include a signed context token that expires after 10 minutes in the returned result fragment. The signed claims bind the `run_id`, category, function, eligible error status, exact displayed error summary, and a SHA-256 fingerprint of the submitted source code. Sign and verify with HMAC using a dedicated server secret (`ERROR_EXPLAINER_CONTEXT_SIGNING_KEY`); reject invalid, expired, mismatched, or ineligible tokens before calling Workers AI. Look up the exercise description/signature server-side. The HMAC makes token contents tamper-evident, not secret; the token must not contain source code.
- Place the explain button and token inside the result fragment that displays that error. When `/run` is submitted, retain that exact submitted-code snapshot with its `run_id`; the explain action sends that snapshot, not code edited afterward. Send the snapshot with the token and `consent=true`. The server computes its fingerprint and compares it with the signed claim before calling Workers AI. Return `{run_id, explanation}` and render it into that result using text-safe DOM APIs. A new run clears/replaces the old result and token; permit retries under the rate limits below. Ignore responses whose `run_id` no longer matches the displayed result. The token is valid for 10 minutes and can be replayed during that time, subject to rate limits.
- Add a Cloudflare Workers AI `error_explainer` service that accepts validated, bounded context and calls the selected REST endpoint with explicit timeouts, bounded output, and normalized errors.
- Add a small Cloudflare Worker endpoint backed by one named Durable Object instance. Before each AI call, the Render service asks this endpoint to atomically reserve the fixed maximum Neurons for one request against the app's daily budget. The Durable Object stores only the current UTC date and cumulative reserved Neurons; it does not receive learner code or explanation content. When the UTC date changes, reset the counter atomically. Authenticate the endpoint with a shared secret held in Render and Cloudflare Worker secrets. Reject the AI request if reservation fails. Do not refund a reservation after a provider call begins, because a timeout may occur after Cloudflare has processed the request.
- Use `httpx` (already in `requirements.txt`) for the Cloudflare REST API; no provider SDK is needed. Build JSON Schema from the Pydantic response model, use Workers AI JSON Mode, then validate returned JSON with Pydantic. Keep the provider call isolated behind one service function.
- Send to Workers AI the submitted source code, server-validated exercise/function identifier, trusted exercise description/signature where useful, eligible status, and a clipped error summary. Do not send full test files, hidden test names, IP address, or arbitrary browser text. Secret-pattern redaction is out of scope for these beginner algorithm exercises. Treat code and output as untrusted input because either can contain prompt injection.
- Prompt injection is text in code comments, strings, or errors that tries to change the model's task. Prompt wording cannot reliably prevent it. Limit its impact by giving the model no tools, shell, database, browser, hidden tests, credentials, or access to other users' data. Use a short fixed instruction and clearly separate code/error as untrusted data. Limit the task to explaining the error, allow uncertainty, prohibit full solutions, and do not use model output to trigger application actions.
- Cap the complete prompt at 6,000 model tokens and generated response at 350 tokens. Use a pinned tokenizer compatible with the selected model; reject requests over the cap before reserving Neurons. Validate the structured response with Pydantic and render it as escaped text. Never execute or automatically apply generated code. Do not log submitted code, full prompts, or raw provider responses; logs may record request IDs, status, latency, and bounded error codes without learner content.
- Use Workers AI JSON Mode with a versioned Pydantic response contract. Version 1 requires `error_type` (`invalid_syntax`, `indentation_error`, `unclosed_delimiter`, `invalid_token`, or `unknown_syntax_error`), `meaning` (maximum 400 characters), `likely_cause` (maximum 400), `concept` (maximum 200), `suggested_fix` (maximum 300), `hint` (maximum 300), and `confidence` (`low`, `medium`, or `high`). Define confidence as a qualitative estimate, not a calibrated probability: low means the evidence is ambiguous, medium means one cause is plausible but uncertain, and high means the parser message and location strongly support the explanation. All fields are required; reject extra fields. Send a simple compatible JSON Schema, then validate every response with Pydantic, including lengths, allowed values, and semantic requirements. Provider schema support does not replace server-side validation.
- Add an in-memory limiter for explain requests: one request every 15 seconds and at most 10 requests per hour per client/IP, plus at most two concurrent provider calls per Render process. Per-client and concurrency limits are per process and reset on restart; the daily Neurons budget is global and persistent through the Cloudflare Durable Object. Permit retries after errors under the same limits; retain a successful answer on the page to avoid repeated calls for that result.
- Enforce an app-wide daily budget of 8,000 Workers AI Neurons, reserving 2,000 of the 10,000-Neuron Free allocation for other account usage and estimation variance. Before each provider call, a Cloudflare Worker asks its Durable Object to atomically reserve 232 Neurons, the rounded-up maximum estimated cost for a 6,000-token prompt and 350-token response at the selected model's published rates. Reject reservations that would exceed 8,000. This allows at most 34 maximum-size calls per UTC day. The quota Worker accepts only authenticated reservation requests and receives no learner content. Keep the Cloudflare account on Workers Free; never configure paid fallback or automatic upgrade.
- Add environment configuration such as `ERROR_EXPLAINER_ENABLED` (default false), fixed provider/model, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `ERROR_EXPLAINER_CONTEXT_SIGNING_KEY`, timeout, per-client limits, max concurrent calls, input/output token limits, and daily Neurons budget. Create a dedicated account-scoped API token with only the Workers AI permissions required for inference; verify the minimum permissions before deployment. Fail closed with a clear disabled state when required settings are missing. Never expose secret values in errors.
- Add an operational kill switch through the enable flag, consistent with the existing `EXECUTION_ENABLED` pattern.

## Consent and data handling

- Send the submitted code for the selected run, a clipped error summary, and server-known exercise context to Cloudflare Workers AI only after explicit consent. Bound the complete prompt by the token limit in Proposed architecture.
- Put the brief consent checkbox beside the explain button. Keep the button disabled until it is selected, send `consent=true` with the request, and enforce consent at the endpoint. Do not use a separate dialog.
- Do not add age verification. Confirm the service operator's account eligibility, Cloudflare agreement, and selected model license.
- Avoid storing prompts, code, or responses in an application database in the initial feature.

## Step-by-step delivery

### Step 1 — Set up provider, quota guard, and evaluation cases

- Use Cloudflare Workers AI REST API with `@cf/meta/llama-3.3-70b-instruct-fp8-fast`, JSON Mode, and Pydantic validation. Verify the Free account can invoke this exact model and the schema is accepted; do not substitute models silently.
- Keep the Cloudflare account on Workers Free. Confirm the 10,000 Neurons/day allocation, current request limits, and that exceeding the allowance fails without billing. Do not enable the Paid plan for this feature.
- Review the current Cloudflare self-serve agreement and selected model license/use policy. Keep the feature disabled if they do not fit the service. Keep provider details in the platform privacy documentation; keep the checkbox wording brief.
- Create a dedicated account-scoped Workers AI API token and verify the minimum permissions required for inference. Fix the endpoint contract as JSON and the signed result-context flow described in Proposed architecture. Require the adjacent consent checkbox before sending code.
- Deploy the quota Worker and Durable Object on Cloudflare Workers Free. Verify atomic reservations, concurrency handling, persistence across restarts, and reset at 00:00 UTC.
- Before service implementation, create and review the 30–40 synthetic evaluation cases and scoring rubric in Step 5.

**Done when:** provider/model/API are fixed, the quota Worker and Durable Object pass atomic-budget checks, the synthetic evaluation set and rubric are reviewed, Cloudflare Free eligibility and limits are recorded, model terms are reviewed, and the app kill switch remains off until setup is verified.

### Step 2 — Add service and configuration

- Implement the Pydantic request/response types and Cloudflare integration in `web/app/services/`.
- Add fail-closed environment configuration and bounded input/output/timeouts.
- Build the instructional prompt and compatible JSON Schema for the versioned response contract; validate all responses server-side. Treat submitted code and error text as untrusted context and enforce the complete-prompt token cap before sending.
- Configure explicit HTTP request timeout and output token limits. Normalize provider timeout, quota, auth/configuration, blocked-response, and malformed-response errors without leaking secrets or raw provider bodies.

**Done when:** service behavior can be exercised with a mocked HTTP client and disabled/unconfigured AI does not affect normal app startup or run requests.

### Step 3 — Add endpoint and abuse controls

- Add the JSON route and Pydantic request model. Explicitly return `403` if `consent` is missing or false. For consented requests, verify signed context, expiry, `run_id`, URL category/function, and eligibility; fetch exercise metadata server-side rather than trusting client-supplied descriptions.
- Add the stated per-client rate/cooldown and per-process concurrency guards. Reserve the global daily Neurons budget through the quota Worker before every AI request.
- Ensure forwarded IP headers are trusted only under the existing trusted-proxy policy. Consider extracting shared limiter mechanics only if it stays simple and does not change `/run` behavior.
- Bound the request body and reject invalid, expired, mismatched, ineligible, or passing-result tokens before contacting the provider.
- Return errors in the JSON shape `{ "error": { "code": "...", "message": "..." } }`. Use `400` for invalid or expired context, `403` for missing consent, `413` for an oversized request, `429` for rate limits or exhausted app daily budget, `503` for disabled/overloaded/provider-quota states, `504` for provider timeouts, and `502` for other provider failures. Cloudflare free-quota exhaustion must never trigger a paid upgrade or billing fallback.

**Done when:** invalid, expired, mismatched, ineligible, passing, oversized, disabled, and over-limit requests do not call the provider; each accepted HTTP request makes at most one bounded provider call.

### Step 4 — Add browser UI

- Extend `execution_result.html` with an explainer action only when the server marks the result eligible and provides a signed context token.
- Wire the action through `app.js` using same-origin `fetch` with JSON. Bind it to the containing result fragment and `run_id`, handle HTMX swaps/history restoration, and ignore responses for a result that is no longer current.
- Add the required brief consent checkbox beside the explain button, plus clear loading/retry/unavailable states, accessible labels/live status, and escaped output. Keep the button disabled until consent is selected.
- Keep the feature hidden or explicitly disabled if not configured; maintain the current same-origin CSP because requests go only to the same-origin JSON endpoint.

**Done when:** only eligible learner-caused failures have an explain action; a new run invalidates/removes the previous action; stale responses are ignored; and UI failures leave ordinary run results intact.

### Step 5 — Implement the evaluation runner and release gate

- Use the versioned evaluation dataset of 30–40 synthetic cases and scoring rubric created and reviewed in Step 1. Store it separately from runtime code (for example `web/evals/error_explainer_cases.jsonl`). Focus eligible cases on parser-produced syntax errors; include excluded results, insufficient-context cases, and prompt-injection attempts in comments, strings, and error text. Do not include real learner submissions or secrets.
- Each case should define the input context, expected error category/type, key facts the explanation must include, facts it must not claim, whether a fix suggestion is expected, and requested explanation level/language. Include malformed or incomplete provider responses and cases where the correct response is uncertainty or a request for more context. First-release eligibility tests cover syntax errors and excluded results only.
- Implement a repeatable evaluation runner that calls the same prompt and structured-output validation path as production, using a mocked/local fixture mode for development and an explicitly invoked live-provider mode for model evaluation. Keep API keys out of dataset files and reports.
- Score the structured fields independently. Calculate error-type accuracy over eligible syntax-error cases only; score abstentions on eligible cases as incorrect. Measure key-fact coverage as the proportion of case-required facts present. Define a critical unsupported claim as a false statement about the cause or a fix that could materially mislead the learner. Score fix validity, language/level, no-full-solution behavior, schema validity, injection robustness, malformed/incomplete response handling, and uncertainty behavior with deterministic checks where practical and a human-reviewed rubric for semantic judgments. The project owner reviews outputs and resolves ambiguous scores; do not rely only on another LLM judge.
- Produce machine-readable per-case results and aggregate metrics, record provider/model, prompt version, schema version, evaluation date, and run mode, and retain a small set of representative failures, including injection and incomplete-response cases, for review. Set an initial baseline and regression thresholds before prompt/model changes.
- Treat the selected 70B model as a hypothesis, not an assumed quality guarantee. Before production, require at least 90% error-type accuracy across eligible syntax-error cases, 85% key-fact coverage, zero full-solution disclosures, and zero critical unsupported claims in the reviewed benchmark. If it misses a threshold, do not launch it; compare another model available through the same Free Workers AI plan and rerun the identical benchmark.
- Treat the dataset as a curated benchmark, not proof of general correctness; review cases and scoring criteria when the exercise catalog, prompt, or provider model changes.

**Done when:** all benchmark cases have explicit expected facts and prohibited claims, the runner is reproducible, and the selected model meets the release thresholds with a baseline report for the model/prompt/schema. No real learner data is used.

### Step 6 — Tests and security review

Add focused automated coverage (the repo's tests use `unittest` and FastAPI `TestClient`) for:

- prompt/context bounds, clear separation of fixed instructions from untrusted code/error data, Pydantic response validation, prompt-injection cases, and incomplete-response handling;
- first-release eligibility metadata for parser-produced learner `syntax_error` results versus blocked-code policy rejections and other excluded results;
- signed context issuance including source-code binding, expiry, tampering, run/category/function mismatch, missing consent, replay within the token lifetime under rate limits, stale UI response rejection, and proof that client-authored status/error fields are rejected;
- no provider call for disabled, passing, invalid, or oversized requests;
- timeout, provider quota, malformed response, and generic provider failure handling;
- per-client rate/cooldown, per-process concurrency, token, and global daily Neurons budget enforcement. Test the Durable Object's atomic concurrent reservations and UTC reset with Cloudflare Worker tests;
- no API key, submitted code, full prompt, or raw provider response in logs or user-facing errors;
- escaped rendering and UI eligibility for each result status;
- existing `/run` behavior and proxy trust remain unchanged.

Do not send actual learner code/output to a live provider in unit tests; mock the provider transport.

**Done when:** focused unit tests pass locally, the benchmark meets agreed baseline/regression thresholds, and existing execution/security behavior shows no regression.

### Step 7 — Deploy safely and observe

- Add the Workers AI API token and quota-Worker shared secret only in Render environment settings; add the quota secret and Durable Object binding in Cloudflare Worker configuration/secrets. Do not commit secrets.
- Deploy with `ERROR_EXPLAINER_ENABLED=false`, verify health and existing execution, then enable with conservative limits.
- Check provider usage/quota and Render logs/metrics after a small manual trial. Keep the kill switch documented and easy to use.
- Update README with optional setup, privacy disclosure, current provider/model/free quota caveat (with check date), and failure behavior. Keep offline instructions independent of AI.

**Done when:** the production feature is confirmed enabled within provider quotas, kill switch is verified, and platform use remains available without AI.

## Initial release exclusions

- No automatic AI calls after every test run.
- No AI in the offline download.
- No user accounts, stored conversations, or application database in the first version. The Cloudflare Durable Object stores only the daily Neurons counter.
- No AI-generated code patch or automatic editor changes.
- No promise that a provider's no-cost tier will always exist or cover unlimited use.

## Main repository touchpoints

- `web/app/routers/exercises.py` — new explainer route and limits (or a focused new router).
- `web/app/services/` — explainer orchestration and Cloudflare Workers AI integration.
- `web/main.py` — router registration and, if needed, request-body middleware.
- `web/templates/fragments/execution_result.html` — action/result UI.
- `web/static/js/app.js` — event handling if not handled directly by HTMX.
- `requirements.txt` — pin Pydantic and a tokenizer compatible with the selected model; use existing HTTPX for provider calls.
- `web/tests/` — mocked endpoint/service/security tests.
- `web/evals/` — versioned benchmark cases, evaluation runner, and generated reports (with secrets excluded).
- `cloudflare/` — quota Worker and Durable Object source/configuration for the global daily Neurons budget.
- `cloudflare/` tests — verify authentication, atomic reservations, persistence across restarts, and UTC reset behavior.
- `README.md` — optional feature configuration and privacy/operations documentation.

## Risks to keep visible

- Cloudflare Workers AI's Free allocation is finite and model costs vary in Neurons; keep the account on Free and stop on exhaustion. Review Cloudflare's agreement and the selected model's separate license/use policy before enabling.
- Current execution `error` and `timeout` statuses do not establish learner fault. Eligibility must be explicit metadata produced at the execution boundary and fail closed when provenance is uncertain.
- Provider free quotas and data handling are changeable; verify before launch and use provider-side caps where available.
- Per-client and concurrency limits are per process; the app-wide daily Neurons budget uses the Cloudflare Durable Object counter.
- Submitted code and error context go to Cloudflare after explicit consent. Prompt injection cannot be reliably eliminated; use the containment controls in Proposed architecture and measure robustness in the evaluation set.
- LLM explanations can be wrong or overly revealing. Keep them advisory, concise, bounded, and focused on concepts rather than solutions.
- Public execution already uses local mode on the no-Docker hosting path described in the README. The explainer adds an external API call and must not broaden code execution permissions or expose the API key to the execution subprocess.

## Implementation instructions

### General rules

- Always use English as your main language.
- Use ASD-STE100 to communicate the results after each turn.
- Never commit any changes. Leave them for manual commit and push.

### Before touching code

- Read the files you'll change plus their callers and tests. If possible, find one existing example of the same kind of thing to follow it as a template.
- Search for existing helpers and abstractions before writing new ones.
- Verify any API, signature, or config key in the code or docs. Never assume it exists.

### Architecture and consistency

- Follow existing patterns, naming, folder structure, and layer boundaries, even where you'd choose differently.
- Don't introduce a second way of doing something that already has one (HTTP client, state, logging, errors, config).
- Don't add new top-level folders, paradigms, or dependencies unless there is a justified need for it.

### Scope

- Implement what the plan step asks, nothing more.
- Keep public interfaces and file formats unchanged unless the plan requires it.
- Note unrelated problems you find in the final report. Don't fix them.

### Code quality

- Small, single-purpose functions with descriptive names. No magic values, no duplicated logic, no speculative abstractions.
- No dead code, commented-out code, debug prints, or stray TODOs.
- Follow the linter, formatter, and type config. Never disable rules or add untyped escape hatches to get things passing.
- Follow the project's error-handling style. No empty catch blocks, no hardcoded secrets, validate input at boundaries.

### Verification

- After each step, run unit tests (see README for instructions). Fix failures before moving on.
- Add tests for behavior changes, following existing test conventions. For bug fixes, write the failing test first.
- Never weaken, skip, or delete tests to make them pass. If a test fails, decide whether the code or the test is wrong and fix the right one.
- Don't claim something works unless you ran it. If you couldn't run it, say so.

### Autonomy and stopping

- Resolve small ambiguities yourself using existing project conventions.
- Stop and ask only if:
  - the plan contradicts what's actually in the code, or the architecture can't support the step cleanly,
  - a step needs a new dependency, schema change, or public API change not in the plan,
  - you hit a failure you can't diagnose after a reasonable attempt,
  - an action is destructive (drop, force-push, reset --hard, mass delete).
- Never silently skip or alter part of a plan step. If you deviate, say so in the report.

### Unit of work

- Make each change a single logical unit: one plan step, or one coherent part of it. It must leave the project building, with lint and tests passing, and include its own tests and doc updates.
- Never mix concerns in the same unit (feature plus refactor, or two unrelated fixes).

### Commit boundaries (the assistant does not commit)

- Don't run git commit, git add, or any command that alters history or the index.
- In the final report, add a suggested commit message.
