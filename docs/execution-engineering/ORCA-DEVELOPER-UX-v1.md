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

### 7.1 OpenCode2 launch binding — mandatory Orca terminal (Developer ruling 2026-11-13)

**Default interpretation:** when the Developer says **"lanzar OpenCode2"**, **"ejecutar OpenCode2"**, **"iniciar reviewer/worker con OpenCode2"**, or asks to resume an existing local OpenCode2 agent, **local semantic execution MUST originate in an Orca-owned, visible terminal**, either Windows or native WSL, in the specifically authorized host and isolated worktree. The same rule applies to implementers, explorers, reviewers and synthetic model calls. No extra `@OpenCode2` actor or plugin is needed to activate it.

**Surface responsibilities:**

- **ChatGPT Web / competent Control** fixes scope, authority, subject commit/tree, `Operation`, `ExecutionAttempt`, model/provider, host platform, worktree and result/receipt target *before* launch.
- **Orca** owns the visible terminal/worktree correspondence. Reuse an already-qualified Windows or native WSL Orca binding; choose platform based on the authorized worktree and native dependencies, not convenience. In a WSL UNC worktree that Orca recognizes as Linux, allow native shell auto-selection; do not force unqualified `--shell` overrides.
- **OpenCode2** is invoked as the semantic executor *inside that Orca terminal*, using its installed qualified exact executable/version/hash and the frozen request, never by a detached shell or an unrelated process.
- **Commander** is a bounded mechanical observation/transport/execution utility only. It MAY run previously determined read-only `--version`, hash, model-catalog, server-status or similar preflights when authorized; these are **not** semantic agent launches. It MUST NOT invoke `opencode2 run`, start a semantic OpenCode2 agent, perform source exploration, construct launch scripts or operate as a replacement for Orca.
- **GitHub Actions** is a distinct remote fallback binding, not the default interpretation of "launch OpenCode2". It requires its own explicit competent authorization, new remote `ExecutionAttempt`, exact terminal `effect_state=NONE` for the notebook and qualified cross-host exclusion; it never silently replaces the Orca launch.

**Deterministic reuse-before-discovery sequence for every launch:**

1. Reobserve existing original attempt/session first. If RUNNING or `UNKNOWN`, reconcile; do not create another. Verify developer grant, Product/control boundary and isolate ownership.
2. Select the already-existing Orca notebook/workstation binding and exact Windows or WSL task worktree; prove host, worktree, shell and terminal are correctly paired. Reuse the prior Orca terminal when safely owned. Do not perform fresh tool archaeology when the qualified binding is still current.
3. Check the installed OpenCode2 binary version/hash, selected provider and **exact model**, effective permissions, quota/cost safety, resource capacity and write-set. No inferential model call until these preconditions are competent.
4. Launch **once** via the qualified Orca terminal/agent mechanism; capture `orca_worktree_id`, `orca_terminal_id`, platform, `opencode_native_session_or_process_id`, `ExecutionAttempt`, original request hash and exact result/receipt identity. A terminal tab label is not evidence of process identity.
5. Observe the original process using Orca/native receipt and durable GitHub Transport after the meaningful join; no Commander polling, duplicate start, auto retry or Product authority inference.
6. If the Orca launch command/profile or terminal correspondence is absent or unqualified, **STOP** with `BLOCKED_ORCA_BINDING` and report the exact missing identity/precondition. Never substitute bare PowerShell, Windows Terminal, WSL shell via Commander, Actions or Cloud merely to complete a launch.

**Scope note:** this section governs *local OpenCode2 semantic execution* across TS execution workstreams. Read-only operational preflights from non-Orca tools remain allowed within their independent mechanical contracts. This document does not authorize any new model provider, installation, Product effects, parallel inference, retry or automatic remote fallback. The canonical EE operating contract points here; Product SOT/Control decides what work is permissible.

### 7.2 OpenCode V2 unified station and retired old name (20 November 2026)

**For every NEW local invocation use the canonical command `opencode` and, where Orca selects an agent by ID, pass `--agent opencode` explicitly.** The Developer has retired the name OpenCode2 and does not authorize new calls through it; historical references in §7.1 mean **OpenCode V2** without starting a separate executable. The one managed Windows npm package and one managed native WSL npm prefix both returned v2.3.2 at station qualification. Keep the §7.1 mandatory visible Orca terminal, exact worktree, grant, model/provider/cost control and original result/receipt. New launches cannot rely on the Orca GUI's persisted historical default.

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
