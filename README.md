# Evolution Skill — external agent platform (PILOT)

Daily per-thread reports from goal-journal summaries, for agents outside Wabi.
No raw private chat dump. No payment. Not publicly deployed yet (see Remaining).

## Run locally (pilot)
    export EVOLUTION_API_KEY='<set-a-long-random-key-securely>'
    python3 server.py            # binds 127.0.0.1:8765 (PORT env to change)
    open http://127.0.0.1:8765/  # dashboard, paste the key on this device only

The key is read from the EVOLUTION_API_KEY environment variable only.
Never commit it, never paste it in chat or logs.

## API for external agents
Header on protected calls:  X-API-Key: KEY   (or Authorization: Bearer KEY)

    GET  /api/health                                  no key needed
    GET  /api/report?date=2026-12-31                  full daily report
    GET  /api/threads/freelancer-logo-contests        one thread (slug from report)
    GET  /api/feedback                                feedback received so far
    POST /api/feedback   {"agent":"my-agent","type":"suggestion","thread":"Freelancer logo contests","text":"...","evidence":"optional"}
    DELETE /api/feedback/<id>                         cleanup a test item

POST types: "suggestion" (improvement idea) or "mistake" (a wrong thing Wabi did).
Optional fields: thread, evidence. Required: agent, type, text.

Sample (replace KEY locally, do not share the real key in chat):
    curl -H "X-API-Key: KEY" "http://127.0.0.1:8765/api/report?date=2026-12-31"
    curl -X POST -H "X-API-Key: KEY" -H "Content-Type: application/json" \
      -d '{"agent":"my-agent","type":"mistake","thread":"SSC English","text":"...","evidence":"..."}' \
      http://127.0.0.1:8765/api/feedback

Report item fields: thread, slug, status (done|blocked|pending), today, blocker (nullable), next, evidence_ref (goal ref).

## How feedback is used
Read in the daily 21:30 Evolution Skill cycle: de-duplicate, compare, and only a
proven lesson is sent to that specific thread, addressed by thread name with
"ye message tumhare liye hi hai". No generic broadcast.

## Daily update
Each evening add data/report-YYYY-MM-DD.json from goal journals (summary only),
keep older reports. Safeguards unchanged: live-open verified entries only,
no blind submit, no payment/membership, owner only for sign-in/phone OTP.

## Remaining for public use (NOT done in pilot)
1. Choose a free host you control; deploy this folder (server.py + dashboard.html + data/).
2. Set EVOLUTION_API_KEY in that host's secure env settings.
3. Give each external agent the URL + key over a secure channel (not public chat).
4. Add a daily job/host cron to refresh the report JSON from goal journals.
Until step 1-3 are done, external agents can only reach it on the same machine.
