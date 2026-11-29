# TS EE — Orca + OpenCode V2 unified station method v1

status: NONPRODUCT_STATION_METHOD_OPERATIONAL_BOUNDED
authority: TS_EXECUTION_ENGINEERING_NONPRODUCT_ONLY
Product_authority: NONE
Product_effect: NONE
date: 2026-11-20
scope: original authorized Windows notebook + Ubuntu-24.04 WSL; provider-native CLI management
original_validation: native Orca terminal + Windows and Linux CLI version readbacks
Independent_Review: NOT_RUN
Product_adoption: NONE

## Current operative checkpoint — 2026-11-29

- **Orca default migration PASS**: Developer selected canonical OpenCode and disabled legacy agent. Signed installed Orca v1.4.281 (same signer and wrapper) and ready runtime `a1b8a299-2f5b-437b-bc3c-d4f53ef6f231` verified. Native [agent readback](https://github.com/mauedgar/ts-execution-transport/blob/69d3e9fdd821ac72252be4630b571189fd73938d/results/TS-EE-005-ORCA-DEFAULT-V14281-READBACK-20261129-001/TERMINAL.md) lists `opencode.default=true`, `codex.default=false`, no `opencode2` enabled. This supersedes all historical stale-default statements below; it does not delete aliases or prove historical session custody. No reinstall or blanket E7 requalification.
- **Neutral WSL current read-only preflight PASS**: active signed WSL, Ubuntu-24.04, UID1000, trusted anchors and exact target absence [receipt](https://github.com/mauedgar/ts-execution-transport/blob/66f19a71a962afcfd624ec684f723ac479e6d8c4/results/TS-EE-005-ORCA-WSL-NEUTRAL-CURRENT-OBSERVATION-20261129-001/TERMINAL.md). No create/register/lease effect. Next use distinct guarded create-only action and supported folder registration, with exact current preconditions and qualified owner route. Historical failure remains evidence; no Product paths modified.
- **Remaining operational gates**: historical alias/session ownership, neutral WSL workspace and lease, Desktop host admission; see [current operational guide](https://github.com/mauedgar/ts-execution-lab/blob/ef6d7d610df49f9412235f5f079bf202d26b61b9/docs/stations/TS-EE-INFRASTRUCTURE-OPERATIONS.md). Product_effect NONE.

## Historical checkpoint — 2026-11-27 (superseded current-state observations; retained evidence)

This checkpoint supersedes historical pending E7/MAT-XFORM statements, not the original evidence or authority boundaries.

- **Orca/WSL E7**: original protected-root provision, native leaf relay, independent original receipt and owned terminal closure complete; selective main integration [receipt](https://github.com/mauedgar/ts-execution-transport/blob/dc5fe134b2ac0a9c2d137081c056ab57a048694d/results/TS-EE-004-E7-SELECTIVE-INTEGRATION-20261126-001/INTEGRATION_RECEIPT.md). E7 runner embeds one historical attempt; do not reuse that attempt. No independent kernel lineage or arbitrary descendant-custody claim.
- **MAT-XFORM Notebook**: exact bounded UTF-8 physical admission and PR84 canonical integration [receipt](https://github.com/mauedgar/ts-execution-transport/blob/d75ce22b2601e3f008d3888811425a0a2a0e2722/results/TS-EE-004-PR84-NOTEBOOK-INTEGRATION-20261125-001/MERGE_RECEIPT.md). Use the admitted protected Windows station for data ingress only; this does not qualify native WSL materialization or direct write_file.
- **Actual Orca default still stale**: [native readback PID8264](https://github.com/mauedgar/ts-execution-transport/blob/5b3bfe7348d6f6ab253ecc733c1347f6ecb960f7/results/TS-EE-004-ORCA-WSL-INTEGRAL-RESIDUAL-20261127-001/DEFAULT_BINDING_RECEIPT.md), v1.4.265 and pinned hashes unchanged; opencode2.default=true, opencode.default=false. New work still uses explicit opencode. Version-matched [Settings documentation](https://github.com/stablyai/orca/blob/v1.4.265/docs/site/content/docs/settings.mdx) exposes enabled/disabled agents; [CLI reference](https://github.com/stablyai/orca/blob/v1.4.265/docs/site/content/docs/cli/reference.mdx) exposes agent installed readback, no documented default-agent setter in that reference. Owner uses supported Settings → Agents UI to choose canonical OpenCode if exposed; verify actual default with native readback before disabling legacy ID or removing standalone aliases. Never edit settings DB, private RPC, permissions, credentials, historical sessions or npm-generated bins to force migration. If UI does not expose the setting, report exact blocker; explicit opencode is the existing safe route.
- **Actual registry gap**: [native observation PID15248](https://github.com/mauedgar/ts-execution-transport/blob/caf58719db57b5318f94b306737e4df9b4eadb86/results/TS-EE-004-ORCA-WSL-INTEGRAL-RESIDUAL-20261127-001/REGISTRY_RECEIPT.md), 19 registered worktrees. Tecnotron UNC roots report linux, FitFlow UNC root reports win32; no neutral TS EE Linux-native root in relevant inventory. Do not touch Product registrations without competent owner. Version-matched [terminal docs](https://github.com/stablyai/orca/blob/v1.4.265/docs/site/content/docs/terminal.mdx) say WSL filesystem repos are launched through wsl.exe -d <distro>, while Windows-path repos opened via WSL use /mnt; actual metadata must still be checked. New nonProduct neutral station preflight [original request](https://github.com/mauedgar/ts-execution-transport/blob/868fdaccfc23a099ea2b7930c4520007dd7cc2e6/requests/TS-EE-004-ORCA-WSL-NATIVE-NEUTRAL-20261127-001/PREFLIGHT.json) checks active Ubuntu-24.04, native UID, trusted home path and exact target absence before any create-only folder registration. No new model inference, Product checkout or historical replay. Default migration and neutral native WSL proof are distinct obligations.
- **Usage remains per responsibility**: select exact host/worktree, verify Linux native cwd and executable or Windows native equivalents, acquire a visible owned lease, separate explicit agent grant, settle receipts, exact close + host-scope absence. No permanent open shells or bulk cleanup. Existing [lease lifecycle](ORCA-VISIBLE-TERMINAL-LEASE-LIFECYCLE-v1.md) remains authoritative. No new policy.

### Residual owner action and WSL transport cutoff — 2026-11-27 (later observation)

- Supported default selection is verified in exact upstream v1.4.265 source, not merely inferred from documentation. **Settings → Agents → Installed → OpenCode → three-dot menu → Set as default**. See [version-matched AgentCatalogRow](https://github.com/stablyai/orca/blob/v1.4.265/src/renderer/src/components/settings/agents/launch/AgentCatalogRow.tsx#L235-L262) and [technical return](https://github.com/mauedgar/ts-execution-transport/blob/189c08e1d1ed42c0d45b32b6021cf7eb7e4da67e/results/TS-EE-004-ORCA-WSL-INTEGRAL-RESIDUAL-20261127-001/DEFAULT_MIGRATION_SUPPORTED_UI.md). Leave OpenCode 2 enabled until native readback confirms new default and historical session ownership is reconciled. Owner UI action remains outstanding; no unsupported CLI/private RPC/DB modification or package-bin removal. This clarifies existing rule, not new authority.
- Original neutral WSL preflight call05debf73-fb1c-43ce-aa68-99b7b4a366d6 reached provider failure (Timeout - no response from device), no PID or receipt [terminal observation](https://github.com/mauedgar/ts-execution-transport/blob/92f0ea56b10aba8789904204e2a2067e9bf74bff/results/TS-EE-004-ORCA-WSL-NATIVE-NEUTRAL-20261127-001/PREFLIGHT_PROVIDER_FAILURE.md). Native precondition unknown; no creation/registration/lease launched. Device list nominal online but stale last-seen; desktop offline. No blind repeat or cross-host substitution. Require renewed actual notebook responsiveness and reconcile original observation before distinct read-only maintenance preflight. No Product or model effect.

## Outcome: one package per operating system

**Canonical agent/CLI identity: OpenCode V2, CLI command `opencode`.** The term "OpenCode2" in existing TS/Developer launch requests names the v2 agent family, not permission to select an old independent executable or to bypass Orca. Preserve the 2026-11-13 Developer ruling in `ORCA-DEVELOPER-UX-v1.md` §7.1: any *new local semantic* OpenCode invocation MUST originate in a visible, Orca-owned Windows or native WSL terminal attached to the exact authorized host/worktree and attempt. Commander is mechanical preflight/transport only; it does NOT launch semantic inference.

| Platform | Single canonical package / binary | New launches |
|---|---|---|
| Windows | npm global `@opencode/cli`, currently v2.3.2 under fnm Node 24.21.0 | `opencode` through a Windows Orca-owned terminal |
| Ubuntu-24.04 WSL `tsops` | npm global at stable user prefix `/home/tsops/.local/opt/opencode-managed`, currently v2.3.2, native Linux Node 22.23.3 / npm 10.9.9 | `/home/tsops/.local/bin/opencode` through a native WSL Orca-owned terminal |

Compatibility-only: `opencode2` on Windows resolves to the npm 2.3.2 via existing `C:/Users/Mauri/.local/bin/opencode2.cmd`; in WSL `/home/tsops/.local/bin/opencode2` is a symlink to the SAME managed V2 binary as `opencode`. Neither compatibility alias needs an independent installer, model selection or service. Do NOT use or migrate back to Windows old standalone `C:/TS/tools/bin/opencode2.exe` v2.0.26 or WSL old `/home/tsops/.local/opt/opencode-2.1.0` as a fallback for NEW work. Historical installations remain physically preserved for existing sessions/effects. Do not remove old binaries, services or Orca terminals until their owners/effects are reconciled.

## Current native evidence ceiling

- Windows `opencode --version` and npm package readback both `2.3.2`; native Windows alias `opencode2.cmd --version` also `2.3.2`.
- WSL new isolated npm install original PID `9512`, exit `0` after `293.15s`; `@opencode/cli@2.3.2` installed in stable user prefix, native Linux ELF x86-64, CLI binary SHA256 `e6543f6e5c39c40971ba38afd1819ac852c29ac735b5a89065d3d148d47f27ad`. Linux `opencode` and compatibility `opencode2` both return `2.3.2` and realpath to the same managed executable.
- Orca Windows `1.4.265` status `ready / reachable / connected`, runtimeId at qualification `247c3eb7-94c7-4615-a1a9-f485ddcb0a68`. This ID is historical after restart and MUST NOT be reused as current without observation.
- One isolated new Orca terminal attempt `TS-EE-ORCA-OPENCODE-WSL-TERMINAL-PREFLIGHT-20261120-001-A001`: Orca native `terminal create` returned original `ok=true`, visible terminal handle `term_cc5e6abb-7cc5-487d-97c1-2ca92e64a1f1`, incarnation `f66aaa22-9de2-4d73-a3aa-e2c9ea6bd278` on neutral station `C:/TS/station`; `show` confirmed connected, non-orphaned WSL prompt. A single frozen `opencode --version` send was accepted with original requestId `f837e145-7b56-4506-a90e-a3fd2fa80cd6`; `terminal read --screen` printed `opencode v2.3.2` and returned to the Linux prompt. No inference or Product work.
- The diagnostic tab was closed via native `orca terminal close --terminal <exact handle> --json`, original PID `2608`, `ok=true`, exact handle/tab, `ptyKilled=true`. An earlier unsupported `--tab` syntax was denied with `invalid_argument`, effect NONE, and was not replayed.
- This qualifies a narrow current **CLI installation + Orca-owned visible WSL terminal/version-echo binding** only. It does NOT attest an arbitrary Linux child PID/UID/namespace/exit, independent provider authenticity/signatures, model inference, reviewer completeness, or Product execution/acceptance. E0b/E1 deeper custody remains separate.
- Original requests are published in `mauedgar/ts-execution-transport@22a8e54c0041cc66289e5b22185d0e71914a1b1f:requests/TS-EE-ORCA-OPENCODE-WSL-TERMINAL-PREFLIGHT-20261120-001/REQUEST.md` and `mauedgar/ts-execution-transport@a81fa5047d6b185c6912e27c67dcd487fe8547d3:requests/TS-EE-ORCA-OPENCODE-WSL-VERSION-PROBE-20261120-001/REQUEST.md`. Tool original outputs were observed in the ChatGPT Web Control turn; this method document is a derivative summary, not an authenticated byte-identical CLI stdout archive.

## Update mechanics: no new version-numbered prefix per release

Before a new technical update: observe original attempt(s) and live processes; verify known published stable target, native provider/OS, package source/integrity, disk, exact executable paths and targeted write-set; preserve terminal and service owners. Never perform automatic or blind retry.

Windows, in an authorized bounded station maintenance action: use the current npm global prefix with an exact version:
`npm.cmd install --global @opencode/cli@<verified_version> --no-audit --no-fund`.
Verify both `opencode --version` and `npm.cmd list --global @opencode/cli --depth=0`. Do not separately update `opencode2.cmd` compatibility shims or rename live binaries.

Linux from the authorized notebook, using native Ubuntu `tsops` tools with explicit PATH (no Windows-injected binaries):
`wsl.exe --distribution Ubuntu-24.04 --user tsops --exec /usr/bin/env HOME=/home/tsops PATH=/home/tsops/.local/bin:/usr/bin:/bin /home/tsops/.local/bin/npm install --global --prefix /home/tsops/.local/opt/opencode-managed @opencode/cli@<verified_version> --no-audit --no-fund`.
Verify `/home/tsops/.local/bin/opencode --version`, `opencode2 --version`, installed package version, Linux ELF target, realpath and SHA-256. The same stable prefix and its bin symlinks persist across future package updates. Do not install from an unverified remote `curl | bash`, duplicate numbered folders or copy Windows `node_modules` into WSL.

The exact `<verified_version>` is a *placeholder in the method*, never pass it literally to a machine. All new platform mutations require their own competent request/attempt and precondition checks. Avoid updating while relevant sessions/services are active or effects are uncertain.

## Orca/agent usage

- New semantic work: competent Control freezes Product-or-nonProduct subject and grant, isolated worktree, platform, exact model/provider/effort/cost permission, native terminal and result/receipt. Orca is launch/terminal correspondence; OpenCode V2 is the optional semantic executor; Git/competent Product Control owns Product meaning.
- Prefer Orca's supported native `OpenCode` agent integration using the actual v2 executable. Do not assume Orca's GUI default was changed by these CLI package updates: its actual agent command/host and terminal must be read/qualified before any *new* semantic launch. Old native `OpenCode2` UI requests remain aliases to the same v2 family, not a second distribution.
- Windows and WSL retain independent credentials/config/DB/services; no copying secrets, Yolo/trust changes, global model pinning, account migration or unapproved inference.
- For a real Linux-repository task use an Orca-owned native WSL repository/worktree, not the neutral Windows station diagnostic terminal; source/validation remains the competent Product's responsibility.
- Legacy Orca terminal `orphaned` statuses after runtime upgrade require exact owner/effect reconciliation before closing. Do not infer empty effect from GUI labels or process silence.
- Orca itself remains WinGet-managed v1.4.265; official v1.4.266 existed on GitHub at cutoff but was not yet indexed in WinGet. Do not run unqualified parallel/multiple installer upgrades merely to match a newer release; Orca update choices remain separately version/hash/runtime-bound. The installed provider already exposes `agent-cli-update.v1`, but the native agent update mechanism is not a substitute for this verified npm prefix ownership until its actual behavior is qualified.

## Superseding Developer ruling: retire opencode2 (2026-11-20)

The Developer explicitly withdrew the use of the name `opencode2` for all new work. **Only `opencode` is the qualified command**, and Orca native agent launches must explicitly select `--agent opencode` until the persisted default is migrated. Historical alias observations above remain evidence of previous versions/links, NOT a recommendation to use them.

Native current `orca agent installed --json` reported `opencode2.default=true`, `opencode.default=false`. The official `@opencode/cli@2.3.2` manifest advertises both `opencode` and `opencode2`, so npm updates may regenerate the latter. **Physical removal of both user-owned and npm-created aliases is BLOCKED_PRECONDITION_DEFAULT_AGENT**, not confirmed, because deleting first could break Orca's implicit launches. Qualify the native Orca default/disabled-agent setting and verify `opencode.default=true` before performing guarded OS alias removal. No direct Orca settings DB mutation, no rewriting secrets, no deletion of old sessions or a stale historical binary. The predecessor's compatibility rules are superseded for future dispatches.

**Required terminal lifecycle:** [Orca Visible Terminal Lease Lifecycle v1](ORCA-VISIBLE-TERMINAL-LEASE-LIFECYCLE-v1.md). Create an Orca visible terminal only in an existing authorized repo/worktree, bind attempt and host/runtime/incarnation, then close that exact terminal once the responsibility finishes and all effects have settled. Verify `close.ptyKilled=true` and scoped absence in the native terminal list before claiming operational closure. Never bulk-close shared/running/orphaned/UNKNOWN sessions.

## Boundary

TS EE station integration is technically operational at the CLI/visible-terminal layer. Product_authority NONE; Product_effect NONE; Remote State P0/P2 physical and PR63 untouched; Kernel replacement NO_GO; Beta Run008 paused. This document does not supersede the deeper original Orca provider custody/Windows-WSL child-exit qualification or invent an Independent Review. Do not promote synthetic, historical or agent-model results from this station verification.
