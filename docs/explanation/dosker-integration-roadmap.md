# DOSker Integration Roadmap

> Each slice gets its own plan, written when the slice starts. Execute a
> slice with the `executing-plans` skill.

- **Date**: 2026-11-25
- **Status**: Approved
- **Design**: `docs/explanation/dosker-integration.md`
- **Strategy**: Reliability first, then the 10.0a backend, the session
  decision, CI parity, and acceptance. Each slice is one complete path that a
  reviewer can verify alone.

## Strategy

The slices follow risk and dependency order. A slice is not a layer or a file
group. Each slice delivers one complete path through the host client, the
Dosker image or volume, the guest command, and the recorded result. A reviewer
can verify each slice alone.

Reliability is first. Every later slice depends on its evidence and its stable
fingerprint. It is the smallest end-to-end tracer on the existing Dosker path.
One build or run must survive a parallel start. The result must hold the eight
evidence fields and the extender digest. Two builds of an unchanged module must
give one fingerprint. Without this slice, the 10.0a comparison, the CI
baseline, and the acceptance evidence would record facts that change on every
build.

The 10.0a backend is second. It extends the trusted path to the period
toolchain. The gate stays narrow: the identity verdict and the behavior
markers, not the test-EXE bytes. It needs the stable fingerprint and the
evidence from the first slice.

Sessions is third. It resolves a design tension and adds no backend. The
parallel run now uses one container per record, a read-only volume pool, and a
per-module lock. The slice either makes the design's session model real or
amends the design to the current model. It depends on reliability only, because
the retry and the evidence show whether the current model is sound. It comes
before CI because CI and acceptance must run the model that the design records.

CI parity is fourth. It installs the client and both toolchains on Linux and
adds the nightly macOS arm64 job. It follows the 10.0a backend and the
reliability evidence. It cannot compare a Docker baseline with results that
hold no identity evidence.

Acceptance and docs is last. It records what shipped: the actual check counts,
the volume pool, the read-only mounts, the per-module lock, and the resolved
gaps. It needs every earlier slice to be true.

The client, the setup, the V2 backend, and the whole-image path are already in
place. This roadmap covers the remaining gaps.

The byte-identical whole image is out of scope: the data objects, the
`__cnvs2d`/EFG stub, the exact link order, and the run-time libraries. The
existing `image_plan.py` plan, build, and coverage path stays in scope as a
regression check only. No slice claims an identical image.

Each slice is thin and independent. A slice that cannot be verified alone is
too coarse. Plans are written just in time, when the slice starts.

## Slices

### Slice 1 — reliability

Foundation for every later slice. It makes the Dosker start survive the empty
volume-holder error found in the 8-worker run. A start that reads `invalid
volume holder: the holder file is empty` must retry with a fresh volume or
repair the holder. The failed attempt and the repair must appear in the log.

The slice adds the FR-012 and NFR-003 result evidence to every build and run:
backend, image tag, image digest, engine, agent version, guest exit code,
duration, and output SHA-256. It prints the image tag, the digest, the engine
command, and the guest exit code. It writes the same facts to the log. It
records the DOS/4G 2.01a extender digest from the setup.

It adds the Doskerfile digests, the image digests, the pinned Dosker version,
and the volume pool to the fingerprint (FR-018). It removes or normalizes the
wlink map creation time from the fingerprint, because the current map timestamp
caused 250 fingerprint-only record refreshes (NFR-004).

The record schema, the tests, `docs/reference/tooling.md`, and
`docs/explanation/findings.md` change with the tool. The slice is in scope only
for the existing backend and the existing image path. It is standalone because
a stable, identified result is the base of the 10.0a comparison, the CI
baseline, and the acceptance evidence.

- **Status:** Implemented
- **Depends on:** —
- **Requirements:** FR-010, FR-012, FR-018, NFR-003, NFR-004
- **Manual prerequisites:** None for the retry and the metadata. The agent
  version may need a Dosker machine-readable feature. If it is absent, the
  client parses the text output and records the risk.
- **Plan:** `docs/explanation/dosker-integration-plan-reliability.md`
- **Done when:** A run that meets an empty volume holder recovers through the
  retry or the holder repair, and the log records it. The run writes no partial
  result for the failed attempt. One record result holds the eight evidence
  fields and the extender digest. The printed run line holds the image tag, the
  image digest, the engine command, and the guest exit code. The log holds the
  same four facts. Two consecutive builds of an unchanged module give the same
  fingerprint, and no record is stale for a map-time reason. `store.py check`
  and the unit suite pass. The tooling page and the finding agree with the
  tool.

### Slice 2 — dosker-10a-backend

Adds the period toolchain to the Dosker path. `harness_dos.py` gains
`--backend dosker|legacy`. The `dosker` value builds on the `freedos:1.3`
base plus the `screamer-watcom10-tools` volume. It does not read the host
`work/watcom10` tree. The `legacy` value keeps the current DOSBox-X build.

The command line, the exit codes, the artifact names, and the result record
stay as they are (FR-001). The slice proves the gate on `free` first, then on
the full module set: the identity verdict and the behavior markers must match
the V2 and DOSBox-X baseline. A test-EXE byte difference alone does not fail
the gate, because the static data order can differ (RD-001).

The slice is standalone because the 10.0a path is one complete build path with
one clear pass or fail. It does not change the default backend.

- **Status:** Implemented
- **Depends on:** Slice 1 (reliability)
- **Requirements:** FR-001, FR-004, FR-017, SC-001, SC-002
- **Manual prerequisites:** None. The 10.0a volume and the extracted tree are
  restored.
- **Plan:** `docs/explanation/dosker-integration-plan-10a-backend.md`
- **Done when:** `harness_dos.py build --module free --backend dosker`
  produces the same identity verdict as the baseline, and the built module
  gives the same behavior markers through the existing run path. The 10.0a
  build reads `screamer-watcom10-tools` and does not touch `work/watcom10`.
  `--backend legacy` still runs the DOSBox-X build. The full buildable module
  set has no new verdict or marker difference, and the differences are recorded
  as byte-count-only diagnostics. The unit test for the backend switch passes,
  and the tooling page and the finding record the result.

### Slice 3 — sessions

Resolved the open design tension between FR-008 and NFR-002. Option B was
chosen: the design now records the per-record container model. `run.py` starts
one harness subprocess per build and per behavior check. Each call starts one
container and removes it in a `finally` block. A parallel run uses one
read-only V2 toolchain volume per worker and a per-module lock. The 25-module
session model is rejected, because a 25-module behavior session produced 24
false failures (RD-003) and the reliability slice validated the per-record
model (RD-006).

It is standalone because it changes or confirms the session model that CI and
acceptance must run, and it needs no new backend.

- **Status:** Implemented
- **Depends on:** Slice 1 (reliability)
- **Requirements:** FR-008, NFR-002
- **Manual prerequisites:** None.
- **Plan:** `docs/explanation/dosker-integration-plan-sessions.md`
- **Done when:** One model is recorded as the decision. If the session model is
  chosen, a build session covers at most 25 modules, a behavior session covers
  one module, every session stops in a `finally` block, and a test proves the
  stop on failure. If the amendment is chosen, FR-008 and NFR-002 name the
  per-record container model, the read-only volume pool, and the per-module
  lock, and the rationale cites the parallel-run evidence. In both cases, a
  record run leaves no running container, and the design, the tests, the
  tooling page, and the finding agree.

### Slice 4 — ci-parity

Adds the Linux CI path and the nightly macOS path. CI installs the pinned
Dosker 0.1.5 release and QEMU, caches the image store, and runs the record
checks on Linux x86_64. A nightly job runs the macOS arm64 checks (FR-020).

The slice measures the Docker baseline before the comparison and records the
Dosker time. The Dosker record run must stay within two times the baseline
(NFR-001). The slice records the migration parity for SC-001, SC-002, and
SC-003. The existing whole-image plan, build, and coverage path runs as a
regression check for SC-005. No new image work is in scope.

It is standalone because it exercises the installed client, the image cache,
and both toolchains in one CI result. It depends on the reliability evidence
and the 10.0a backend.

- **Status:** In Progress
- **Depends on:** Slice 1 (reliability) and Slice 2 (dosker-10a-backend)
- **Requirements:** FR-020, NFR-001, NFR-005, SC-001..SC-006
- **Manual prerequisites:** A CI runner with QEMU/KVM. The pinned Dosker 0.1.5
  release. A cache for the image store.
- **Plan:** `docs/explanation/dosker-integration-plan-ci-parity.md`
- **Done when:** The Linux x86_64 job installs the pinned Dosker and QEMU,
  restores the image-store cache, and passes the record checks. The nightly
  macOS arm64 job passes. The Docker baseline and the Dosker time are recorded,
  and the Dosker time is at most twice the baseline. SC-001, SC-002, and SC-003
  are recorded with their commands. The existing image plan, build, and
  coverage path runs as a regression check and reports the known coverage gap
  without a false pass. The CI workflow and the tooling page name the jobs and
  the cache.

### Slice 5 — acceptance-docs

Records the accepted state. It updates SC-004 in the design to the current
check counts: 304 for the full check, 300 with `--skip-cross`, 289 with
`--skip-runtime`, and 285 with both flags. It also records the image variant.
In that variant, the whole-image check adds one check after `image_plan.py
build` writes `work/rebuild/STARTH.EXE`, and the compatibility image fails it.
It corrects the Non-Goals check-count line to the same counts.

It updates the design status, this roadmap, the project roadmap
(`docs/explanation/roadmap.md`), `AGENTS.md`, `docs/reference/tooling.md`, and
`docs/explanation/findings.md` for the volume pool, the read-only mounts, the
per-module lock, and the resolved gaps. It confirms the FR-019 future-use table
and names the Dosker feature for each use. It runs the full check and records
the acceptance evidence.

It also records the acceptance evidence for SC-007 to SC-011: no new Python
dependency and no hidden configuration, the updated documents, the setup name
check, the `0x300ec` run, and the `screamer-run:1` build.

It is standalone because it is the final gate that the documents and the tools
agree. The byte-identical whole image stays out of scope. The existing image
path is a regression check only.

- **Status:** Unplanned
- **Depends on:** All four earlier slices
- **Requirements:** SC-004, SC-007..SC-011, FR-019
- **Manual prerequisites:** None. The acceptance step uses the existing
  full-check inputs.
- **Plan:** —
- **Done when:** SC-004 names 304, 300, 289, and 285 and the image variant. The
  design status, this roadmap, the project roadmap, `AGENTS.md`, the tooling
  page, and the findings agree with the tools. The volume pool, the read-only
  mounts, and the per-module lock are documented. FR-019 names the future use
  and the Dosker feature for each entry. The full check reports the documented
  counts when no rebuilt image is at the default path. When the image is
  present, stage 11 adds the image check and reports the known compatibility
  failure. The acceptance evidence for SC-007 to SC-011 is recorded. No open
  Critical or Important finding remains.

## Definition Of Done

All five slices are Implemented. The in-scope success criteria are met. The
full check reports the documented counts in each flag variant, and the image
variant is documented. The byte-identical whole image stays out of scope, and
the known image check failure is documented. No open Critical or Important
finding remains.
