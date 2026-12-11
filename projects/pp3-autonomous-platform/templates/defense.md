# Architecture defense: PP-3

Save this as `defense.md` at the project root. This is the written record of the architecture defense (spec 9.2, subsystem 9): the ADR plus a recorded 5 to 10 minute defense. You write it, not Claude Code: the settings template denies Claude edits to it, because the defense is yours to give.

**Accountable owner (a named person and role):**
**Date:**
**Recording (link or file name):**
**Length of the recording (5 to 10 minutes):**
**ADRs defended (paths):** `docs/adr-architecture.md`, `docs/deployment/surface-and-runtime-adr.md`

Answer each topic in two to five sentences, with the evidence you point to in the recording (a test, a trace, a number). Say where you are unsure and mark an unchecked fact UNVERIFIED.

## Runtime

Which runtime runs the platform (a Claude Code subagent, the Agent SDK headless in your container, Managed Agents, your own loop), and why.

## Topology

Why planner, executor and critic with three workers, and what a single augmented agent could not do (Gate 1).

## Model tier

Which tier does each role, what routing saves, and the quality you gave up for it.

## Deployment surface

Where it runs, how it is isolated (non-root, read-only, egress), and how spend and turns are capped.

## Cost

The SLO in numbers, the measured cost before and after caching and routing, and the figure you still do not trust.

## Risk

The residual risks from the risk register that you accept, the ones you do not, and the working-tier assumptions a named human must confirm.

## Question I expect and my answer

The hardest question a reviewer could ask, and what you would say.

## Sign-off

I gave this defense and I accept accountability for the decisions in it.

Name and role:
Date:
