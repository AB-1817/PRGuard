# PRGuard

A GitHub Action that reviews Python pull requests with a small bug detector and a small code LLM,
on a free CPU runner.

**Status: early prototype, not ready for use.** The detector is an unevaluated placeholder, the LLM
is not fine-tuned, fixes are not tested, and no comments are posted. No quality results exist yet.

## Run locally

Needs [uv](https://docs.astral.sh/uv/). The first run downloads the model.

```
uv sync --extra llm
uv run prguard review --repo /path/to/repo --base main --head my-branch
```

See [architecture](docs/ARCHITECTURE.md) and [progress](PROGRESS.md).
