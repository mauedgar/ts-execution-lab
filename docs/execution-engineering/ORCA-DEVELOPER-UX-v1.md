# Orca Developer UX v1

Status: candidate operating contract

Scope: desktop workstation, Orca GUI, WSL worktrees and observable developer sessions

Authority: Execution Engineering mechanics only; Product authority `NONE`

## 1. Purpose and boundary

Orca is the local control and observation surface for development. It owns neither Product meaning nor lifecycle acceptance. Product repositories, their competent controls and their Upper LC sources continue to decide responsibility, baseline, DoD, validation, review, acceptance, integration and close.

The workstation contract is:

```text
permanent root = stable control surface
task worktree = one bounded responsibility
terminal = one visible role or process
Orca status = operational state, never Product authority
```

No Orca setup may copy `.env`, install dependencies, share `node_modules`, open a browser, launch an agent or start an application. Setup and initial tab commands are informational and must return to the prompt.

## 2. Canonical roots and bases

| Product | Permanent root | New-worktree base | Root board state |
| --- | --- | --- | --- |
| Tecnotron WSL | `/home/tecnotron/workspaces/tecnotron-ai` | `origin/tools` | `Done`, pinned |
| FitFlow WSL | `/home/tecnotron/workspaces/FitFlow` | `origin/develop` | `Done`, pinned |
| TS Execution Lab | `C:/Proyectos-Web/Checkpoint/TS-Execution-Lab` | `origin/main` | `Done`, pinned |

The historical Tecnotron Windows root remains `In progress` while original PID 27032 has unresolved effect state. A default base changes only future materialization; it never updates the root checkout or grants Product authority.

## 3. Standard layouts

Tecnotron:

1. `01 · TEC · Control`
2. `02 · TEC · Shell`
3. `03 · TEC · Validate`

FitFlow:

1. `01 · FF · Control`
2. `02 · FF · App`
3. `03 · FF · Playwright`
4. `04 · FF · Logs`

TS Execution Lab:

1. `01 · TS · Control`
2. `02 · TS · Experiment`
3. `03 · TS · Evidence`

An agent is launched only after the carrier and authority have been checked. Its tab is renamed `10 · Agent · <role>`.

## 4. Worktree creation contract

Before creation, reobserve the competent SOT, base ref and commit/tree, authority, responsibility, DoD, ownership and known effects. Then create without an agent:

```text
orca worktree create \
  --repo id:<repo> \
  --name <product>-<responsibility>-<run> \
  --base-branch <origin/ref> \
  --parent-worktree id:<root> \
  --setup run \
  --reference <issue-or-review-url> \
  --comment "stage=materialized; subject=<exact>; authority=<ref>; DoD=<ref>; attempt=<id>; next=<gate>" \
  --activate \
  --json
```

Persist the creation JSON as the materialization receipt and place the card in `Todo`. Verify the exact carrier before a separate launch:

```text
orca agent launch \
  --agent <agent> \
  --worktree id:<worktree> \
  --surface terminal \
  --prompt <carrier> \
  --json
```

Never place credentials, tokens or private payloads in an Orca comment.

## 5. Board semantics

| Orca state | Operational meaning |
| --- | --- |
| `Todo` | Materialized and bounded; no active attempt |
| `In progress` | Exactly one implementation attempt or external observation is active |
| `In review` | Deterministic validation or independent review is pending |
| `Done` | Terminal return is persisted and all operational obligations are closed |

`Done` does not mean Product acceptance, merge or close. Permanent roots are pinned in `Done` because they are surfaces, not responsibilities. Only real task worktrees circulate through active columns.

## 6. Receipts and terminal correspondence

Every significant execution records:

```yaml
subject:
precondition:
request:
binding:
provider_native_ref:
result:
effect_state:
receipt_ref:
terminal_correspondence:
next_competent_boundary:
```

Distinguish execution success, validation success, Independent Review, Developer acceptance, Product integration and Product close. A technical `PASS` advances only the gate authorized by the competent Product contract.

## 7. Observation and waiting

Use one dispatch per exact `ExecutionAttempt`. While it runs, advance only disjoint authorized work. At the dependency boundary, observe the exact durable result once and reconcile identity and effects.

- Commander is never used for polling or semantic decisions.
- A missing file or silent terminal is not proof of no effect.
- `UNKNOWN` blocks retry, kill, acceptance, integration and cleanup.
- When no qualified wait is available, return `PENDING_EXTERNAL_RESULT` with exact references.
- Never relaunch an attempt merely because its result is late.

### 7.1 OpenCode launch binding — native Orca ownership and bounded delivery (Developer decision 2026-12-17)

This routing decision supersedes only the 2026-11-13 interpretation of the transport boundary. Preserve the original evidence and all independent platform, tool and project restrictions. New local semantic work executes through a qualified Orca-owned visible terminal or other separately qualified native Orca surface in the exact authorized host/workspace. Orca owns execution and lifecycle; OpenCode performs semantic work; competent Control fixes authority and scope. The visible-terminal binding remains the current qualified execution-surface candidate; this document does not qualify any alternative native surface or authorize any semantic dispatch through Commander.

- **Control** freezes the Operation, ExecutionAttempt, subject, owner, exact host/workspace, provider/model/variant, permission and economic boundaries, input identity/hash, expected result, dependencies and stop conditions before any dispatch.
- **Orca** owns the native execution surface, terminal/worker correspondence and provider receipts. Use the documented interface for the installed version and explicit canonical `opencode` when selecting an agent.
- **Commander** may serve only as a bounded mechanical carrier of a previously determined order to that documented Orca interface, if the exact route is permitted by applicable restrictions and independently qualified. It does not construct prompts, launchers or patches on the host, choose permissions/models, invoke inference directly, execute semantic work, or replace Orca. A command that merely passes through Orca is not automatically admitted. A project document or Developer approval cannot override platform or tool safety restrictions. A refusal, denial, or UNKNOWN must not be routed around through another shell, terminal, agent, provider or transport.
- **Other surfaces** remain separate execution bindings; no automatic Actions, Cloud, raw HTTP, detached shell or alternate credential fallback.
- **Platform and host continuity:** use native Windows or native WSL according to the authorized registered workspace and dependencies; allow Orca native shell selection for a recognized WSL UNC worktree, without unqualified shell overrides. Do not switch hosts on failure. A distinct remote fallback requires explicit competent authorization, a separate ExecutionAttempt, exact terminal reconciliation of the original local attempt with `effect_state=NONE` (retain the original Notebook-to-Actions requirement), and verified cross-host exclusion. No fallback may circumvent a denial or independent restriction.

**Admission and settlement:** reuse the Autonomous Operating Contract §6/§9/§11 operating mechanics and the visible-terminal lease lifecycle. Before effect, reobserve and reconcile the original attempt/session first; RUNNING or UNKNOWN never admits a second launch. Verify the original session and pending inbox, exact host/runtime/workspace/terminal/incarnation, complete frozen command/request and hash, native executable/version/hash, effective permission boundary, explicit provider/model/variant, quota/cost policy, resource capacity, write-set and receipt acquisition. All required runners/carriers must already exist and be verified; no on-host construction. Where continuation requires an existing confined session, select an existing-session-only operation that fails closed on absence; do not assume `run --session` cannot recreate a session (OpenCode 2.5.1 source demonstrates otherwise). One authorized dispatch; accepted delivery is not semantic completion. Join exact original native request/session/message/terminal results, reconcile effects and close only settled owned resources. No polling, blind retry, inferred Product acceptance or automatic privilege/credential change.

**Status and evidence ceiling:** the Developer approves this method direction, not a blanket new transport admission. The Desktop OpenCode 2.5.1 no-tool session has verified persisted deny-all metadata and no inference; see [admission receipt](https://github.com/mauedgar/ts-execution-transport/blob/f18095a499a125d9600c1ec307dfd553f1f05cc6/results/TEC-OC-DESKTOP-NOTOOL-20261216-A001/SESSION_ADMISSION_RECEIPT.md) and [dispatch frontier](https://github.com/mauedgar/ts-execution-transport/blob/bb7cc6075edbb21fd514693cb7bd3ee72ca2b1bf/results/TEC-OC-DESKTOP-NOTOOL-20261216-A001/SEMANTIC_DISPATCH_FRONTIER.md). Native semantic delivery, effective policy, actual quota/billing and terminal receipt remain separately unqualified on that attempt. Historical denied Notebook Q03 and Aware incidents remain fenced. If a compliant exact binding is unavailable, stop at BLOCKED_ORCA_BINDING and report what is missing; use the competent owner-native surface only for independently authorized work, never to evade a refusal. Product effect/authority NONE.

**Prompt carrier selection — prefer native, reuse before transport (2026-12-17).** The [Desktop default shell receipt](https://github.com/mauedgar/ts-execution-transport/blob/0e222e7b8ee14781a25cf411ba8e7a3b79fa3c1b/results/TEC-OC-DESKTOP-ORCA-DELIVERY-WITNESS-20261217-001/PWSH_DEFAULT_RECEIPT.md) and [inert end-to-end delivery PASS](https://github.com/mauedgar/ts-execution-transport/blob/47b62e14f6d2e5da4d0ccad1977b6500590b70de/results/TEC-OC-DESKTOP-ORCA-DELIVERY-WITNESS-20261217-002/TERMINAL.md) establish Commander 0.3.6 default pwsh.exe 7.7.1 → Orca 1.4.312 visible local terminal, exact 235-byte command plus enter, expected payload SHA-256, and verified lease close. The preceding CLI rejection is preserved. No model invocation or general semantic transport admission is inferred.

- Prefer a short inline instruction for small requests when the complete argument fits the demonstrated delivery scope. No new intermediate carrier solely to satisfy a prescribed call count.
- For long/multifile prompts, reuse a verified existing UTF-8 file or materialize a frozen prompt/context carrier via an already admitted Git/TS-EXB route. Bind request/attempt, exact source/destination, manifest, bytes, SHA-256, allowed paths, context budget, and receiver identity before delivery. Do not retransmit confirmed carriers or execute their contents. No raw secrets or unrelated repository context.
- OpenCode 2.5.1 native `run --file` and stdin are supported in [exact run source](https://github.com/anomalyco/opencode/blob/d98c6c183c72d0f9aa66108721b2a27c04936df2/packages/cli/src/run/run.ts): regular files up to 10 MiB each; text appended with filename wrapper, not an identical raw prompt; CLI requires nonempty message before attachments. File size is not a model-context guarantee. [Native prompt input schema](https://github.com/anomalyco/opencode/blob/d98c6c183c72d0f9aa66108721b2a27c04936df2/packages/schema/src/prompt-input.ts) supports file attachments; qualify actual content delivery, location and bounds in the intended native session. Do not substitute a path-only instruction requiring unavailable read permission. Existing confined session continuation must use existing-only API semantics, not `run --session` auto-create behavior.
- Orca 1.4.312 [agent launch flags](https://github.com/stablyai/orca/blob/v1.4.312/src/cli/specs/agent-launch.ts) include `--prompt`, not `--prompt-file` or attachment flags. Do not assume forwarding of arbitrary OpenCode flags. Use an admitted native OpenCode interface inside the owned Orca surface. Keep the launch instruction short, and the large immutable input separate where this reduces delivery complexity. Compare measured time, tool calls, byte fidelity and model context in a future bounded attachment witness; source support is not native qualification.

No new transport, scheduler, permission expansion, or semantic dispatch authority is introduced. Owner-native semantic launch, effective enforcement, quota/billing and terminal evidence remain unqualified. For the existing small synthetic request, retain the original inline prompt and ID; no carrier needed.

### 7.2 OpenCode V2 unified station and retired old name (20 November 2026)

**For every NEW local invocation use the canonical command `opencode` and, where Orca selects an agent by ID, pass `--agent opencode` explicitly.** The Developer has retired the name OpenCode2 and does not authorize new calls through it; historical OpenCode2 references mean the current OpenCode 2.x family without starting a separate executable. The one managed Windows npm package and one managed native WSL npm prefix both returned v2.3.2 at station qualification. Keep the §7.1 qualified native Orca surface, exact worktree, grant, model/provider/cost control and original result/receipt. New launches cannot rely on the Orca GUI's persisted historical default.

**Default migration PASS; physical alias removal HOLD.** [Native default readback](https://github.com/mauedgar/ts-execution-transport/blob/69d3e9fdd821ac72252be4630b571189fd73938d/results/TS-EE-005-ORCA-DEFAULT-V14281-READBACK-20261129-001/TERMINAL.md) confirmed opencode.default=true and no enabled opencode2 on Notebook. [Residual custody disposition](https://github.com/mauedgar/ts-execution-transport/blob/20680e1b590c3ec6a46d7878a2a65e8aafe49eaf/results/TS-EE-005-RESIDUAL-CUSTODY-20261203-001/TECHNICAL_RETURN.md): new work uses opencode only; historical paths retained pending owner/session reconciliation. npm publishes both bin names and may recreate generated shims, so physical absence is not an established package invariant. No deletion, process stop, package reinstall, database edit or new opencode2 dispatch. Physical removal is not completed or silently waived.

### 7.3 Mandatory terminal lease closure when a responsibility completes (20 November 2026)

An Orca terminal is a **responsibility-owned leased resource**, not a permanent accumulating service. New terminals are created **on demand** in the exact existing authorized repository/worktree and must be **closed by exact native handle** after original execution/effect receipts have settled, before claiming the responsibility fully operationally closed. Preserve a durable record of handle, runtime ID, incarnation, host/worktree, original attempt and closing receipt. `orca terminal close --terminal <verified-handle> --json` must return `ok=true`, matched handle/tab and `ptyKilled=true`. Then `orca terminal list --json` must show that handle absent with the original host covered by `hostScope.hostIds` and the exact owner-host coverage rule in the current lease contract, including only its explicitly admitted distinct paired-runtime omission exception. A running model/process, shared shell, pending original result or `UNKNOWN` prevents closure. No unqualified bulk close; `--all` also destroys saved layout and agent-resume records, and `worktree rm` is a separate gate.

The exact per-repo native open/show/read/close/no-longer-listed flow was qualified without model inference on an existing TS EE worktree. Implement it per each competent Product Control rather than pre-opening terminals for every Product. Full procedure and test IDs: [Orca Visible Terminal Lease Lifecycle v1](ORCA-VISIBLE-TERMINAL-LEASE-LIFECYCLE-v1.md). This is nonProduct method evidence only, and does not prove Windows→WSL child PID/UID/namespace/exit custody.

## 8. FitFlow Issue #25 — ADMIN Playwright

Materialize `fitflow-issue25-admin-playwright-001` only from a freshly observed `origin/develop` and link Issue #25. Start the authorized application stack explicitly in `02 · FF · App`, then discover the listener:

```text
orca ports --worktree id:<worktree> --json
```

Do not hardcode a port. In `03 · FF · Playwright`, use an ephemeral named headed session:

```text
playwright-cli -s=fitflow-issue25-admin-001 open <advertised-or-connect-url> --headed
```

Keep the terminal and browser visible. Use `console`, `requests`, tracing, screenshots or video only as required by the DoD. Credentials come from secure local environment injection, never from chat history or Orca comments. Close the Playwright session at the end, persist the trace or equivalent evidence, return the technical result to FitFlow Control, and verify that the worktree has no accidental changes.

## 9. Tecnotron Beta Run 001

Reconcile attempt 002 and its external result before any new implementation. Do not replay Phase 1 or create another attempt. While the original provider effect is unresolved, preserve `PENDING_EXTERNAL_RESULT`.

Only after the exact OpenCode v2.2.1 binding returns competent `PASS` may the same binding be qualified on desktop and a Phase 1 worktree be materialized from `origin/tools` with Issue #34. Implementation, deterministic validation and independent review use separate sessions. Phase 2 remains prohibited until competent acceptance.

## 10. TS-BEADS-036

Materialize `ts-beads-036-b-first-001` from a freshly observed `origin/main` as `EXPERIMENTAL / Product authority NONE`. Recover and publish the pending 036 report before new experiment work; do not repeat TS-BEADS-035.

Continue B-first with isolated Dolt. Alternative A remains an informational transition only. Never write the shared Product store, migrate Tecnotron, or create another Kernel, scheduler or storage layer. Persist result and receipts before returning control to `TS- BEADS`.

## 11. Cleanup gate

A task worktree may be removed only when all conditions are true:

- terminal result and effect state are known;
- durable evidence is persisted;
- no live or unverifiable terminals remain;
- Git is clean, or every local change is explicitly preserved;
- the task owner and next competent boundary are recorded.

Before removal, capture `worktree show`, `terminal list --include-visual-layouts`, `git status` and the final receipt. Root worktrees are not cleanup candidates.

## 12. Acceptance checklist

- YAML parses and contains only the exact ordered tab titles.
- Setup and tab commands are informational-only.
- No `.env` copy, dependency installation, `sharedDirectories`, automatic browser or automatic agent exists.
- A test worktree per repository reproduces the exact layout.
- Opening a worktree leaves Git clean and starts no application process.
- FitFlow demonstrates Orca URL discovery, visible headed browser, observable Playwright terminal, named session, recoverable trace and clean closure.
- Roots are pinned in `Done`; only bounded responsibilities remain active.
- Every meaningful effect has a reconstructable receipt and terminal correspondence.

This contract refines the developer surface only. It creates no Product authority and does not override any Product-local SOT, Upper LC source, TASK, DoD or acceptance boundary.
