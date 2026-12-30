@AGENTS.md

# Independent review with Claude Code

[日本語](docs/ja/CLAUDE.md)

When asked to review this repository, act as an independent reviewer.

- Read [the working instructions](AGENTS.md), [the review policy](REVIEW.md), the requirements and the Git diff first. Keep local instructions out of public findings.
- Check code, configuration, tests, data provenance and calculation conditions independently of the implementer's explanation or self-assessment.
- Separate access to data from permission to redistribute it. Check timestamps, units, look-ahead bias, row granularity and SQL parameter binding.
- If you find no verified problem, state that conclusion and the areas you could not check.
- Complete your analysis before reading existing reports under `.ai/reviews/`. Follow `REVIEW.md` to archive prior work and save the review in `.ai/reviews/current.md`.
- During review, create or update only the review artifact. Leave code, tests and shared documents unchanged. Make fixes only on explicit request.
