# Mandatory paid API approval checkpoint

Phases 1–6 closed locally. Phase 7's offline provider infrastructure is implemented. One separately approved GPT-6 Luna verification request was attempted on 2026-12-19 and returned a sanitized `provider_error` without usage details. The ledger retains a $0.00151125 uncertain reservation; actual billing is unknown. No further live inference is authorized by this checkpoint. The owner reports $5 in credits and a dedicated restricted project key.

Before any further live inference, reconcile the uncertain reservation against authoritative provider usage/request records. Then verify current pricing, model access and external limits with the owner, and obtain separate approval of the specific task and spend. Keep auto-reload off. Supply credentials through a local secret manager, never chat or Git. Use the local ledger, single-use approvals, request ceilings and no automatic paid fallback. External monthly limits and auto-reload settings remain unverified.

Phase 7 guardrails: $0.25 aggregate live testing, $3 cumulative application authorization, $1 key monthly and $4 project monthly externally configured. These are ceilings, not permission to spend. The local ledger cannot enforce other clients' usage. See [financial controls](ai/README.md). This checkpoint remains mandatory for future paid calls or increases.
