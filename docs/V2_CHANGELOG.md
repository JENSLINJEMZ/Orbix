# V2 changelog

## Unreleased

- Added immutable typed contracts for execution modes, task status, action
  requests, plan steps, and bounded plans.
- Added a side-effect-free authorization policy for screen observation, guide,
  background, and drive requests. Drive requires explicit consent and a
  desktop-control permission; high-impact actions require confirmation.
- Added unit tests for validation and policy decisions.
- Added Freefall and ORBits architecture, execution-flow, feature-matrix,
  security, and implementation research documents under `docs/research/`.

No V1 routes or desktop behavior were changed by this unit.
