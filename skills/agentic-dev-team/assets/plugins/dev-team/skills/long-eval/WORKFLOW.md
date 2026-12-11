---
name: long-eval
description: "Run an eval that takes longer than one cloud-session container lifetime \u2014 agent calibration, prompt A/B sweeps, judge-panel scoring \u2014 so it survives the frequent container recycles that kill in-process work. Use when the user says \"run this long eval\", \"the eval keeps dying on restart\", \"make the eval survive restarts\", \"resume the eval\", \"keep the eval alive\", or when a full-corpus calibration/benchmark will clearly outlast a single session. Ships a restart-durable engine + CLI so nothing is re-invented per eval."
---

# long-eval

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/long-eval.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
