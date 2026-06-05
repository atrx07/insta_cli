# Insta_cli

Instagram research and experimentation toolkit built around `instagrapi`.

> Status: Active Lab Project

## Project Structure

```text
Insta_cli/
├── main.py                  # latest Main CLI entry point
├── mass.py                  # latest Mass CLI entry point
├── README.md
├── CHANGELOG.md
├── main_versions/           # archived Main CLI versions
├── mass_versions/           # archived Mass CLI versions
├── issues/                  # issue drafts and investigation notes
├── notes/                   # project notes and benchmark summaries
├── sessions/                # generated locally, ignored by Git
├── logs/                    # generated locally, ignored by Git
└── mass_logs/               # generated locally, ignored by Git
```

## Components

### Main CLI

General Instagram utility CLI.

Features:

- Session picker
- Fresh login
- Account information
- Thread listing
- Thread inspection
- Group detection
- DM and group operations
- Tool capability checks

### Mass CLI

Focused testing environment.

Features:

- Repeated message sending
- Random title rotation
- Delay jitter
- Timing analysis
- Benchmark logging

## Research Goals

- Understand Instagram private API behavior
- Explore session handling
- Benchmark endpoint performance
- Investigate edge cases
- Produce useful bug reports
- Learn how real-world API wrappers work

## Current Findings

### Challenge Resolver

Observed:

```text
ChallengeResolve: Unknown step_name "STEP_NAME"
```

Issue reported upstream.

### Title Update Benchmark

Observed request duration:

```text
1.6s - 2.4s
```

Endpoint latency dominates execution time.

## Disclaimer

This project is used for learning, testing, debugging, and research.
