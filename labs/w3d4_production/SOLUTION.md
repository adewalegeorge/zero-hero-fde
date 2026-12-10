# Solution walkthrough: w3d4 Production readiness

Read this after you attempt the lab. The reference code is in `solution.py`.

## What the solution does

1. **`is_retryable()`** reads `status_code`. 408, 409, 429, and 5xx are
   transient; other 4xx codes are bugs in the request. Connection and timeout
   errors have no status code but are transient. Everything else is a bug and
   is raised.
2. **`call_with_retries()`** loops up to `max_attempts` times. On a retryable
   error it computes the delay: `retry-after` when the server sent one (the
   server knows best), otherwise full jitter. Before sleeping it checks the
   deadline and gives up early if the wait would overrun it, so the caller
   still has time to fall back or queue the work.
3. **`handle_response()`** checks `stop_reason` before touching content. A
   refusal can come with no content at all. The returned `user_message` is
   neutral; the category goes to the logs, not to the end user.
4. **`wrap_untrusted()`** escapes the tag name inside the document, so the
   document can't close the wrapper and continue as if it were the system.
   `detect_injection()` is a list of named regular expressions; the names go
   into logs and dashboards.
5. **`redact_pii()`** runs emails, cards (Luhn-checked), SSNs, then phone
   numbers. The Luhn check keeps tracking numbers readable for whoever debugs.
6. **`log_record()`** builds one flat dict per call: request ID, model, status,
   tokens, and latency. Prompts appear only as a redacted, truncated preview.

## Choosing a platform

| Question | What to check |
|---|---|
| Where must data stay? | Each platform's regions and data residency options. Bedrock and Vertex AI run in the customer's cloud account and regions. |
| How does the customer buy? | An existing AWS, Google Cloud, or Microsoft agreement and committed spend often decide it. |
| Which features do you need? | New features and models can reach the Claude API first. Check each platform's docs for the features your design uses. |
| Who runs identity and quotas? | Cloud platforms use the cloud's IAM and quota systems; the Claude API uses its own workspaces and keys. |

For Atlas Freight, Bedrock is a sound choice if the features they use are
available there, because procurement and data residency are already solved.
Confirm feature availability before you promise a date.

## Why it matters to an FDE

- Production reviews ask the same questions every time. Answering them with
  code and tests, instead of slides, gets a launch approved.
- Most outages in LLM features are retry storms, silent truncation, or logs that
  leak data, not model quality.
- A customer's security team will try prompt injection on day one. Show them
  layers: isolation, least privilege, tripwires, and human review for risky
  actions.

## Common mistakes

- Retrying every exception, including 400s and your own bugs.
- Adding a retry loop without turning off the SDK's, so one call becomes 12.
- Fixed delays or backoff without jitter, so workers retry in lockstep.
- Ignoring `retry-after`.
- Reading `content[0].text` on a refusal and crashing on an empty list.
- Logging the full prompt "only for debugging".
- Treating an injection detector as the defense instead of a signal.
