# check-readme-badges

Fails when a GitHub Actions badge in `README.md` or `README.Rmd` cannot show a status:

- the old link form, `https://github.com/<owner>/<repo>/workflows/<name>/badge.svg`. GitHub
  shows "no status" for it whenever it names a branch, and it can show "failing" when the
  checks pass. Use `https://github.com/<owner>/<repo>/actions/workflows/<file>.yaml/badge.svg`,
  which is what `usethis::use_github_actions_badge()` writes;
- a badge for a workflow file that is not in `.github/workflows/`;
- a `?branch=` that does not exist (e.g. `master` after a repository moved to `main`).

Only badges for the repository itself are checked. Each problem is an error annotation on the
README line. Codecov and CRAN badges are not checked.

| input | notes |
| --- | --- |
| `path` | directory holding the README(s) and `.github/workflows/`; default `.` |
| `repository` | `owner/repo` whose badges are checked; default the calling repository |
| `token` | used to look up branches; default `github.token` |

Used by the `R-CMD-check` workflow on a push to `main` only (input `check-readme-badges`, default `true`).
