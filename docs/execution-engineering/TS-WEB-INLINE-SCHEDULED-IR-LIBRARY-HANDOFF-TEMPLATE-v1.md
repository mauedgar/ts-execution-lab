# WEB_INLINE — Scheduled Independent Review + verified Library handoff template v1

```yaml
id: TS-WEB-INLINE-SCHEDULED-IR-LIBRARY-HANDOFF-TEMPLATE-v1
owner: TS_EXECUTION_ENGINEERING
kind: EXECUTION_BINDING_DISPATCH_TEMPLATE
scope: WEB_INLINE_SCHEDULED_ONLY
status: ACTIVE_DISPATCH_TEMPLATE
Product_authority: NONE
Product_effect: NONE
Independent_Review_adjudication: NONE
```

## Purpose and authority

This document repairs the **launch prompt contract**, not the Product reviewer responsibility or independence policy. The existing binding is `docs/execution-engineering/TS-WEB-INLINE-INDEPENDENT-REVIEW-BINDING-v0.md`. Its Library hop is mandatory for the Library-routed scheduled WEB_INLINE arrangement (default for substantive or uncertain-size reports); the previous shortened launch phrase ("consume handoff and execute IR") was **insufficient because it did not explicitly instruct the reviewer to persist ORIGINAL**. An immutable review handoff alone does not guarantee that the scheduled executor follows the separate transport contract.

The operator MUST replace the four tokens `<FROZEN_INPUT_GIT_REF>`, `<REVIEW_ID>`, `<EXECUTION_ATTEMPT>`, and `<EXPECTED_GIT_RESULT_PATH>` with the exact current authorized values. The scheduled task's **prompt itself** must contain the complete instructions below, even if the frozen handoff already references the binding. No new Product authority, review scope or retry is granted.

## Required scheduled task prompt (copy verbatim; replace tokens only)

```text
Consumí íntegramente <FROZEN_INPUT_GIT_REF> y ejecutá en ESTE contexto separado
una sola Independent Review WEB_INLINE STRICT_READ_ONLY conforme al input.
Review_ID: <REVIEW_ID>. ExecutionAttempt ORIGINAL: <EXECUTION_ATTEMPT>.
Resultado GitHub final previsto (NO escribirlo desde esta tarea):
<EXPECTED_GIT_RESULT_PATH>.

Verificá la identidad del sujeto Git exacto y la correspondencia del inventario
con la evidencia congelada. Evaluá la totalidad del alcance permitido e informá
findings/advisories, cobertura real, pruebas realizadas y limitaciones.
Si Control suministra fuentes literales y prohíbe adquisición adicional, no
confundas esa evidencia con adquisición independiente. Para contexto suministrado, utilizá los bytes literales completos del pack
congelado incluidos en el despacho; no gastes la ejecución recuperando de nuevo
fuentes ya suministradas. Si falta evidencia material, declaralo explícitamente.
Sólo adquirí fuentes adicionales si el alcance independiente lo requiere y autoriza.
No amplíes el alcance,
no ejecutes código candidato ni modifiques Product, PR, CI, Neon, secretos,
roles, staging ni producción. Separá revisión semántica de custodia: el único
write permitido es crear el ORIGINAL y subir ese mismo archivo a Library,
fuera de Product. Las herramientas de custodia están permitidas exclusivamente
para materializar/hash/verificar/publicar el ORIGINAL en Library, no para
cambiar el sujeto ni adquirir nuevas fuentes prohibidas.

Generá exactamente UN ORIGINAL íntegro como bytes UTF-8 inmutables, sin límite
artificial de longitud ni síntesis obligatoria. No omitas evidencia, findings,
advisories, relaciones ni ledger para ajustar el transporte. Calculá
el tamaño exacto en bytes y SHA-256 del ORIGINAL. Antes de responder, SUBÍ
ese MISMO archivo a la Library personal de ChatGPT mediante la herramienta
de gestión de archivos/Library que esté disponible (no basta crear /mnt/data).
Confirmá que la herramienta devolvió status=succeeded y guardá el
library_file_id y file_id originales. Volvé a leer/materializar la copia de
Library cuando sea posible y compará tamaño, SHA-256 y bytes con el ORIGINAL.
No infieras éxito de una ruta local, un enlace sandbox o una intención de subida.

La respuesta nativa final debe contener SOLO el recibo compacto de custodia,
no el dictamen completo ni una segunda versión del ORIGINAL. El recibo debe contener:
- review_id, execution_attempt, commit/tree y disposición del ORIGINAL;
- transport_status: LIBRARY_VERIFIED, LIBRARY_UPLOADED_UNVERIFIED,
  BLOCKED_TRANSPORT o UNKNOWN_EFFECT (según la evidencia);
- library_file_id y file_id SOLO si fueron devueltos por la herramienta;
- tamaño byte_length y SHA-256 con método/evidencia; identificá si NO_VERIFIED;
- ubicación/identidad del ORIGINAL y el motivo exacto si hay bloqueo;
- confirmación de que la revisión semántica se ejecutó una sola vez.

Si la adquisición o evaluación semántica no se completó, declaralo como
INCOMPLETE_REVIEW. Si podés concluir de manera segura, preservá UN ORIGINAL
inmutable completo como informe PARCIAL: ledger esperado/adquirido/evaluado,
juicios efectivamente cubiertos con evidencia, findings/advisories reales,
relaciones faltantes y alcance residual exacto. Usá la misma custodia Library
para ese ORIGINAL parcial; no lo presentes como FULL ni como aceptación global.
Si no fue generado, declaralo explícitamente, sin inventar cobertura ni artefacto.
Distinguí la falla semántica de la entrega. No te autodespaches, no repitas el
intento ni cambies modalidad: Control reconciliará el residual autorizado. Si la herramienta de Library no existe, está denegada, falla o no confirma
la persistencia, devolvé BLOCKED_TRANSPORT sin fingir éxito; preservá el
ORIGINAL y su identidad, junto con el enlace de descarga cuando exista.
Si el efecto de subida es ambiguo, devolvé UNKNOWN_EFFECT y NO vuelvas a
subir sin reconciliar el registro original. NO repitas la revisión semántica
para reparar transporte. No reescribas el ORIGINAL ni lo publiques como
resultado GitHub desde esta tarea programada: la publicación GitHub
idéntica por bytes corresponde al Control en puente interactivo.
```

## Control pre-dispatch — fail closed

Before **any** task creation, Control must check and record that:
1. A competent authority already selected WEB_INLINE, the exact candidate Git HEAD/tree and the frozen review input. No older original result or uncertain original attempt is being replayed.
2. All four template tokens are replaced with specific immutable identifiers. The complete Library requirement (explicit upload, succeeded receipt, `library_file_id`, `file_id`, byte length, SHA-256, verification, fail-closed) exists in the actual `automations.create.prompt` sent to the provider, **not only in this reference file**.
3. The scheduled task identity/return target is distinct from Control. A successful scheduling receipt is **SCHEDULED**, never REVIEW_PASS, LIBRARY_VERIFIED or PRODUCT_ACCEPTED.
4. The original result and review attempt are reconciled with provider-native state before a repeated task, run_now, change of surface or bridge operation. A single terminal reviewer result is not restarted due to a transport error.
5. Check whether Library upload tools are available in the selected scheduled context if the platform exposes that fact. If capability is unknown, explicitly classify `UNKNOWN_PRE_DISPATCH_CAPABILITY`; this is **not** proof Library will work, and the scheduled prompt must still fail closed on missing capability. Do not assume a scheduled task inherits interactive tools. If the required capability is known unavailable, stop this route before dispatch; select a competent distinct interactive/manual binding only for an unlaunched authorized review, after reconciling no competing dispatch.
6. Verify coherence between the **frozen input**, chosen custody route and actual outgoing prompt. A blanket `no tools`, `no writes`, `no Library`, or `native final ORIGINAL only` clause that would prohibit the required Library custody is incompatible, unless the frozen source explicitly limits it to semantic acquisition/execution and permits the separate custody write. Do not override a frozen contradictory instruction ad hoc in a task. Repair the prospective unlaunched carrier under the same authorized scope and freeze its exact identity; never amend a dispatched input. Record the selected route, actual prompt reference/readback when supported, template ref, and capability state in the existing dispatch record. No separate gate/service. Compact native custody is an exception governed by the binding, not a substitute for a failed or uncertain substantive review.

7. For supplied-context automatic review, PREPARE the complete verified literal source/evidence pack before dispatch under the [effective automatic IR recovery binding](TS-WEB-INLINE-INDEPENDENT-REVIEW-BINDING-v0.md#effective-automatic-ir-recovery--2026-12-06-prepare-literal-evidence-before-dispatch). Append the exact complete pack to the actual prompt (or use an already-qualified complete accessible artifact binding); a reference-only manifest is insufficient. Validate full Git object bytes, ranges, material dependencies and cross-scope criteria. Do not dispatch an incomplete or unobservable input binding. Preserve any expressly required independent native acquisition separately; supplied data is not independent acquisition.
8. Before scheduling establish the actual separate reviewer context through a competent native owner route. Current create schema alone does not select a thread/model/effort; no assume-independence from task creation, no run_now or replay. Require exact prior custody, unique owner and unlaunched attempt. Stop if context cannot be competently bound. Record prompt content/readback where supported, model/effort observability and applicable cost/capability conditions.

## Control post-run bridge — original bytes only

Observe the same scheduled `ExecutionAttempt` and provider-native terminal receipt, then:
- If `LIBRARY_VERIFIED`, read the precise `library_file_id`/`file_id` and verify original bytes/digest/length/identity in Control before publishing **create-only** to `<EXPECTED_GIT_RESULT_PATH>`. Verify Git blob, commit and readback. Git publication is not Product acceptance.
- If Library uploaded but verification unavailable, perform verification in Control without re-running the review.
- If `BLOCKED_TRANSPORT`, recover the original file from its reviewer output or user-provided attachment; preserve identity and digest. Library can be populated interactively and verified; publish Git original once. Do not reconstruct a full ORIGINAL from a short task summary.
- If `UNKNOWN_EFFECT`, reconcile exact Library identity/destination and original Git target before any retry.
- Never use success of task scheduling, a sandbox link or existence of an MD filename as evidence of verified Library persistence.

## Regression case that motivated this template

Attendance `ATTENDANCE-C5-V8-PR21-WEBINLINE-IR002-20261110-001`,
attempt `ATTENDANCE-C5-V8-PR21-IR002-A001` concluded
`NO_RECOMMEND, 0F/5A` in a separate scheduled context but returned only
`/mnt/data/ATTENDANCE-C5-V8-PR21-IR002-A001-ORIGINAL.md`. The prompt
omitted the explicit Library upload instruction. The user provided the exact
7,374-byte file, SHA-256
`fefd09b618f8e89d56dfce87a64e373259bc717e1188a91a1191c4566f0d04b2`.
Control preserved the original bytes in personal Library
`libfile_24278c95b154819197167c45d83d86d8` and published an identical
Git blob `20918b2d33db875773383497dea93ab183d74b8e` in Transport
commit `00cf96b0c787e6fdba12cd5d7dc441d333abe53e`.
This verified **interactive recovery of an existing original**, not a scheduled
Library upload. No new IR attempt, Product acceptance, integration or production
action resulted.

## Qualification limits

This template is an explicit prompt and audit requirement. It is **not a
guarantee** that future scheduled tasks have the Library tool, that provider
internal isolation is formally qualified, or that user-visible ChatGPT files
automatically persist. The original binding remains
`EXPERIMENTAL_SYNTHETIC_PASS_PENDING_PRODUCT_QUALIFICATION`.
Promoting it to a guaranteed unattended review + Library bridge requires a
separate empirical qualification; do not claim that from this documentation.

## Prospective continuation preparation — 2026-12-06

Use [effective WEB_INLINE-first continuation binding](TS-WEB-INLINE-INDEPENDENT-REVIEW-BINDING-v0.md#effective-web_inline-first-and-integral-review-continuation--2026-12-06-ts-ee-009). For a coherent partition or same-candidate residual, FREEZE its exact primary judgments/ranges, required context, predecessor original IDs and verified completed-vs-unmet ledger, cross-scope criteria and expected result path before scheduling. Do not modify the prompt of an already-dispatched attempt. Whole-review composition and Product acceptance remain separate; each partition has its own immutable ORIGINAL. Use independent manual WEB_INLINE if automatic admission is unavailable and authorized; OpenCode is conditional later, not a required fallback. Record no competing effects, actual reviewer context and exact native receipts. Never count a partial report as a complete review or repeat semantic work to recover a missing transport. If the task cannot return any partial ORIGINAL, preserve the adverse native receipt and classify actual uncredited scope as remaining, not FULL. No automatic task chaining or release on UNKNOWN.

## Dedicated slot dispatch adapter — prospective

Use [dedicated native slot binding](TS-WEB-INLINE-INDEPENDENT-REVIEW-BINDING-v0.md#dedicated-native-reviewer-slot--prospective-method-ts-ee-009). The owner prepares and verifies the actual full prompt while the distinct admitted reviewer slot remains disabled. Exact provider task/conversation/prompt/schedule/previous settled effect readback before enable-once; no old or frozen task rearm, no run_now or recurrence. Task creation in Control not independent. Record actual native context identity and applicable observable model/effort/capabilities; a new role prompt in Control is insufficient. Preserve one ORIGINAL and its exact custody; Library-first unchanged. Alternative direct Git ORIGINAL only when preselected in a new competent separately authorized experimental request, not this template automatically, and actual empirical qualification pending. Existing manual-only reservations unchanged by this adapter. Fail closed before dispatch if required context/evidence/custody cannot be admitted.

## Effective receipt and route overlay — TS EE 009 (2026-12-07)
Apply [current binding](TS-WEB-INLINE-INDEPENDENT-REVIEW-BINDING-v0.md#effective-dedicated-slot-settlement-and-evidence-predicates--ts-ee-009-2026-12-07). Owner PREPARE/admission records exact obligation/scope, candidate, authority and route reservation, prior original/coverage/uncredited judgments, relevant competing-route check, actual provider context and full prompt digest/equality, stage disabled and enable-once receipts. Interactive activation requires same reservation/exclusion. Reviewer reports independent fields: semantic disposition and actual ledger/verdict, original_created, upload_attempted, actual persistent effect, exact file/Library IDs and raw SHA256/bytes/readback, explicit ORIGINAL_NOT_CREATED and upload NOT_ATTEMPTED only when true, or exact UNKNOWN stage/pointer; never infer missing original from missing receipt. Preserve full-as-partial ORIGINAL if possible; no retry, no artificial output cap, no second report. Owner separately records actual native run/delivery, custody state CONFIRMED_VERIFIED/CONFIRMED_UNVERIFIED/NONE_ATTESTED_SCOPED/UNKNOWN, route settlement and acceptance. NONE_ATTESTED_SCOPED requires explicit exact terminal no-create/no-upload/no-effect evidence and relevant scoped reconciliation; unknown delivery alone neither custody failure nor proof of absence. If effect ambiguous, hold affected rearm/residual. Preserve original reviewer upload receipt when available, Control-only verification explicitly labeled otherwise. No historical inference, Product acceptance or new gate. Integral obligation once-only credit by route, not partitions or PREPARE. Existing Library-first and owner routing remain.


## Operative all-IR artifact-first custody — 2026-12-07

[current unrestricted ORIGINAL custody binding](TS-WEB-INLINE-INDEPENDENT-REVIEW-BINDING-v0.md#effective-unrestricted-original-custody--native-text-only-dispatch-retired-ts-ee-009-2026-12-07) supersedes any prior compact native final-text ORIGINAL exception. Apply this template for ALL new scheduled WEB_INLINE IRs, regardless of predicted length. The actual prompt and frozen request must explicitly authorize bounded custody-only creation, exact hash/length, one Library upload and readback of the full immutable ORIGINAL. No artificial length cap, forced simplification/synthesis or partitioning to fit native projection. Final text is a separate concise receipt only; never sole copy of the substantive report. If required artifact route known unavailable, no semantic dispatch under this template; use a competently admitted independent interactive artifact route or block. Unknown capability recorded, fail closed if actual custody fails, preserve existing ORIGINAL exact pointer and no replay. No changes to dispatched attempts, prior holds or Product-specific requirements.


## A004 owner clarification — required literal prompt clause (2026-12-08)

Apply [A004 A01/A02 owner clarification](TS-WEB-INLINE-INDEPENDENT-REVIEW-BINDING-v0.md#prospective-owner-clarification--a004-a01a02-ts-ee-009-2026-12-08). For a still-unstarted semantic scope after a terminal pre-semantic attempt, record exact prior attempt settlement and competent prospective route disposition; never equate prior dispatch with semantic execution or terminal status with absence of effect. No equivalent retry or rearm on UNKNOWN. The actual outgoing prompt must explicitly instruct the admitted reviewer to inspect actual available artifact creation, SHA256 and create-only Library upload interfaces before semantics, report discovery/tool availability as observed, and stop if essential capability cannot be verified. Distinguish NOT_PERFORMED discovery from absent tool, observed denial, failed upload or UNKNOWN effect. Do not require a successful future upload/readback or a speculative write as precondition. If admission and essential interfaces are competent, complete the authorized scope once, create/hash one unrestricted ORIGINAL, upload once, verify raw persisted bytes or preserve exact positive pointer for admitted Control join. No duplicate upload, replay, native-text-only fallback or automatic acceptance. Prior dispositions immutable. This is a source clarification, not proof of automatic semantic delivery or new authority.
