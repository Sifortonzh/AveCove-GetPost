# GoPost Connect

Log in → 连接 → create one credential per client. Save the one-time value in a
0600 file outside the repository. Read only by default. Rotate and revoke in
the same panel. Restart stdio clients after replacing credentials.

## Codex

Install `pip install -r integrations/requirements.txt` in a dedicated Python 3.12+
venv. Add to your own MCP configuration, substituting absolute paths:

```toml
[mcp_servers.gopost]
command = "/absolute/venv/bin/python"
args = ["/absolute/checkout/integrations/server.py"]
env = { GOPOST_TOKEN_FILE = "/absolute/private/codex.token" }
```

## Hermes

Copy SKILL.md to skills/productivity/gopost/SKILL.md in the Hermes profile.
Merge the following into config.yaml. Use a separate token and check the gateway
allowlist before enabling writes. Run hermes mcp test gopost. Telegram requests
use the same tools. No scheduled messages are enabled.

```yaml
mcp_servers:
  gopost:
    command: /absolute/venv/bin/python
    args: [/absolute/checkout/integrations/server.py]
    env:
      GOPOST_TOKEN_FILE: /absolute/private/hermes.token
```

## REST

Prefix https://gopost.avecove.com/api/v1/ with Authorization: Bearer TOKEN.
Open /api/schema in an authenticated browser for OpenAPI. GET get_tasks, today,
get_plan, get_progress, get_recurring_tasks. Filter by start/end, subject,
priority, status. POST writes require Idempotency-Key, unique per logical action.
Retry network/5xx failures with the same payload and key. Refresh on 409.
Agent task events include actor and snapshots. Successful receipts include
reason and result. Supply reason in the JSON body.

- write: create_tasks accepts tasks (1–100 TaskFields objects) for atomic plan import.
  Query first to avoid semantic duplicates. Optional fixed, target, unit.
- update_task requires id, version, changes. complete_task requires id, version,
  confirmed=true. defer_task requires id, version, scheduled_for.
  record_task_progress expects id, version, absolute actual and optional minutes.
  skip_task takes id/version. Never infer completion from partial feedback.
- plan: create_recurring_task accepts task, frequency (daily/weekly/monthly/interval),
  days (ISO weekdays or month days), interval, end, paused, policy (record/carry/ai).
  update_recurring_task also requires id/version. Changes apply to ungenerated
  instances. API dates use Shanghai time. MCP write arguments are payload and
  idempotency_key. Read arguments use filters.

## Memory preview
Configure GOPOST_MEMOS_API (HTTPS API root ending /api or /api/v1 as appropriate)
and GOPOST_MEMOS_TOKEN in the private service environment. Restart GoPost.
Test /notes before enabling notes scope on a new token. Do not grant access to
unrelated notebooks. Memos credentials remain on the service host. GET
/api/v1/memory/search_memos accepts page, q, tag. get_memo requires name,
get_task_memos requires task_id. POST create_memo (content and optional task_id),
update_memo (name, updateTime, content, append by default), link_memo_to_task
(name, task_id, optional unlink). Uncertain writes require checking remote state
before another attempt. No remote delete or background sync. Tested with fixtures only.

### Live integration
Use the authenticated API root including the version prefix. Check auth/me
before enabling the integration. Only the token owner's GoPost-tagged memos
are returned. For update_memo pass both revision and updateTime from get_memo.
Read again on 409. The preflight check is not an atomic remote compare-and-swap.
