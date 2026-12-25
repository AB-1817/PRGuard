# Free-tier limits

Checked 2026-12-25.

| Service | Limit | Source |
|---|---|---|
| Actions runner, public repo | 4 vCPU, 16 GB RAM, 14 GB SSD | https://docs.github.com/en/actions/reference/runners/github-hosted-runners |
| Actions job time | 6 hours per job | https://docs.github.com/en/actions/reference/limits |
| Actions cache | 10 GB per repo; entries unused for over 7 days are removed | https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching |
| Actions artifacts | 500 MB storage listed for the Free plan | https://docs.github.com/en/actions/reference/limits |
| GitHub Pages | 1 GB site, 100 GB/month soft bandwidth, 10 builds/hour soft (not for custom Actions builds) | https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits |
| Hugging Face public storage | Best-effort, no fixed free number | https://huggingface.co/docs/hub/storage-limits |
| Kaggle GPU | About 30 hours per week; 60 min interactive idle timeout | https://www.kaggle.com/docs/efficient-gpu-usage.md |
| Colab free | Limits not published or guaranteed | https://research.google.com/colaboratory/faq.html |

**Not verified:** Kaggle session length, disk and RAM (the docs page did not render; third parties
report 12-hour sessions). The Kaggle GPU page still names a P100, while third parties report it was
retired. Check the notebook settings before Phase 3.

Fork pull requests can read caches of the base branch. Caches written by a `pull_request` run are
scoped to that PR.
