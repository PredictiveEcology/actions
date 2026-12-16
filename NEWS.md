# PredictiveEcology/actions (development)

- **`install-apt-packages` keeps its cache across runner image updates.** The cache key held
  the runner `ImageVersion`, which changes about weekly, so after each update every repo
  downloaded its apt packages again (in the month from 2026-11-04, ~1,100 job-minutes of the
  org's CI). The key is now the Ubuntu version and the package list, saved with a per-run
  suffix and restored by prefix. If an older entry no longer installs, the action downloads
  as before and saves a fresh entry. The `cache-hit` output means a restored entry was used.
- **`install-spatial-deps` also installs what `r-lib/actions/setup-r` apt-installs**
  (`gdebi-core qpdf devscripts ghostscript`), in its cached transaction, so setup-r's own
  uncached install becomes a no-op. The workflows that call setup-r directly
  (test-coverage, test-downstream, pkgdown, the module workflows) and repos with their own
  workflow copies were paying for that download each job (~1,800 job-minutes a month). Set
  the new `setup-r-packages: false` input in a job that does not run setup-r.

- **`citation.yaml` no longer fails when the branch moves during the run.** Its commit job
  pushed from the commit that started the run, so another commit landing in the meantime
  made the push fail. It now fetches the branch tip, commits `CITATION.cff` on it, and tries
  again if the push is rejected, as `render-module-rmd.yaml` does. It also commits only on a
  branch: a `release` run (whose ref is a tag) builds the file as a check but pushes nothing.

- **`R-CMD-check.yaml` checks the README's GitHub Actions badges.** Most PE packages used
  the old badge link, `/workflows/R-CMD-check/badge.svg`, which shows "no status" whenever it
  names a branch, and "failing" for several packages whose checks pass. A new one-minute job,
  `readme-badges`, runs the new `check-readme-badges` action on a push to `main` (a merge into
  it) only; it does not run on pull requests or other branches. It fails on the old link form, on a
  badge for a workflow file that does not exist, and on a `?branch=` that does not exist, with an
  error on the README line. Badges for other repositories, Codecov and CRAN are not checked.
  Callers need no change; set `check-readme-badges: false` to skip it. The self-test runs it on a
  good and a bad fixture README.

- **`R-CMD-check.yaml` installs only the hard dependencies on a `nosuggests` leg.**
  `nosuggests` set `_R_CHECK_DEPENDS_ONLY_` but the install still used `dependencies`
  (default `"all"`), so suggested packages were installed and then hidden from the check.
  On an old R that install can fail outright: on clusters' R 4.3 leg, `ggpubr`'s chain
  reaches `Deriv`, which needs R >= 4.5. A `nosuggests` leg now installs `"hard"`
  dependencies plus `testthat`, `knitr` and `rmarkdown`, as r-lib's `check-no-suggests`
  example does; `extra-packages` are still installed. Other legs are unchanged.

- **`render-module-rmd.yaml` resolves the citations in the `.md` of a module with a bibliography.**
  The `.md` that `keep_md: yes` leaves is the knitted markdown, written before pandoc's
  citeproc and bookdown's cross-reference pass, so a module's README showed `[@key]`,
  `\@ref(label)` and `(ref:label)` as typed, and an empty References section. When the
  `.Rmd`'s front matter names a top-level `bibliography` and keeps the `.md`, a new step
  converts that `.md` once more with `bookdown::markdown_document2()` to GitHub-flavoured
  markdown: citations and the reference list, figure and table numbers, and text references
  are filled in. The chunks do not run again (the input is the knitted `.md`), so the step
  adds a few seconds. Line breaks, front matter and raw HTML (kable tables, figure blocks)
  are kept as written, apart from bookdown's numbers and text references; markup inside an
  `<img>` tag's alt text is removed, as alt text is plain text. A citation inside raw HTML
  stays as typed. If the conversion fails, or its result shows other images than the
  `.md`, a broken `<img>` tag, or more unresolved references, the `.md` is committed as
  rendered, with a warning. A citation key that is not in the bibliography gets a warning
  that names it. The `.md` of any other module is byte for byte as before,
  including one whose `bibliography` sits under another key (`editor_options:` in older
  module templates), which pandoc does not read either. Callers need no change. The new
  `self-test-render-citations.yaml` runs the step on fixture modules, on pull requests and
  weekly, to catch a bookdown release that changes what the step relies on; a failed weekly
  run opens an issue.
- **`install-SpaDES` fails when SpaDES.core did not install.** A failed install was only a
  warning, so the step stayed green and the job failed a step later with "there is no
  package called 'SpaDES.core'". The error now comes from this step and points to the
  warnings that name the package that failed first. SpaDES.core is no longer installed from
  CRAN before its development version, where that copy hid a failed GitHub install.

- **`install-module-sysdeps` installs `libuv1-dev`.** fs 2.x links the system libuv, and on
  R-devel (no P3M binaries) it builds from source; without `uv.h` it failed, and reproducible
  and SpaDES.core failed with it, so a module workflow's devel leg died before its tests.

- **`testthat-module.yaml` can install extra packages and test on more platforms.**
  `extra-packages` installs R packages the module's metadata does not list, e.g. one that
  another module in an integration test needs; separate them with spaces or newlines. They
  are installed by Require with the reqdPkgs, so each is a Require spec (`owner/repo@ref`),
  not a pak ref. `render-module-rmd.yaml` and `pkgdown-module.yaml` take `extra-packages`
  too. `extra-config` adds matrix legs in the same format as R-CMD-check's, e.g.
  `'[{"config":{"os":"windows-latest","r":"release"}}]'`, each named
  `Test module (<os>, <r>)`. The default job is unchanged: one ubuntu-latest job on
  `r-version`, still named `Test module`, so a ruleset that requires
  `testthat-module / Test module` keeps working (#110). Coverage runs on the default job
  only, and `R_VERSION_LABEL` tells a test which leg it is on. With `module-dir`, the
  neighbouring modules are linked by a directory junction on Windows when a symlink is not
  allowed, and a link that fails stops the run instead of leaving the module missing.

- **`render-module-rmd.yaml` commits a module's event-flow figures with the `.md`.**
  SpaDES.core's module template (3.2.1.9068 and later) draws the module's events, and the
  objects each event reads and writes, at knit time, as `figures/<module>_eventFlow.png` and
  one `figures/<module>_io_<event>.png` per event. The render now collects these without
  being listed, and the commit job makes the branch hold exactly the ones the render wrote,
  so the figure of an event the module no longer has is removed. They are added even where
  `.gitignore` covers `figures/`, since the README shows them. The render job also installs
  the font the figures are drawn in (`fonts-noto-core`), and `install-Rmd-pkgs` the packages
  that draw them (ggplot2, ragg, systemfonts, textshaping, xml2, xmlparsedata). Callers need
  no change.

- **`render-module-rmd.yaml` can commit other rendered files with the `.md` (`extra-files`).**
  A module's README shows a version badge that the `.Rmd` downloads at render time, but
  only the `.md` was committed, so the committed badge kept the version it was first
  rendered with. List such files, relative to the module folder (e.g.
  `extra-files: figures/moduleVersionBadge.png`), and the commit job copies each one back
  and commits it with the `.md`. A listed file the render did not write, or a path outside
  the module folder, fails the render job. Without the input nothing changes.

- **The module workflows share one system-library list; `pkgdown-module` and `testthat-module` now have the font libraries.**
  `render-module-rmd`, `pkgdown-module` and `testthat-module` each hand-wrote the same apt
  list, and the font and shaping libraries added in #100 went into only one. Without them
  `textshaping` 1.1.0 fails to build where there is no binary yet (ubuntu-26.04). The list
  now lives in the new `install-module-sysdeps` action, which calls `install-apt-packages`
  (so installs are cached too). The `extra-apt` inputs work as before.

- **`test-downstream.yaml` now stages the Google Drive secret before the check.**
  It put the raw secret into `GOOGLEDRIVE_AUTH`, where the downstream package's tests
  expect a file path, so they could not log in. It now runs `stage-gdrive-auth` and
  passes `GDRIVE_OAUTH_TOKEN` and `GOOGLEDRIVE_AUTH` as `R-CMD-check` does.

- **Service-account keys are accepted again for Google Drive.**
  `stage-gdrive-auth` staged only user OAuth tokens and failed the step on a
  service-account key. It now stages either: a token as `token-path`
  (`GDRIVE_OAUTH_TOKEN`), a key as `sa-path` (`GOOGLEDRIVE_AUTH`), and accepts a key as
  raw JSON as well as base64. `R-CMD-check` and `test-coverage` pass both env vars to
  the tests. A service account still cannot upload into a folder in a person's My
  Drive; the action prints a notice saying so.

- **`testthat-module.yaml` takes an optional `GOOGLEDRIVE_AUTH` secret.**
  Module tests that read Drive inputs are now logged in automatically, with no auth code
  in the module: the workflow adds a login helper to `tests/testthat/` in the runner's
  checkout (never committed), which both the test run and the coverage run load. The
  secret is staged after every install step and reaches only those two steps. A
  credential that does not work fails the test run.

- **`install-SpaDES` no longer installs SpaDES.experiment or the `SpaDES` metapackage.**
  SpaDES.experiment is deprecated (in favour of SpaDES.project) and archived, and its build
  failed on every run. Before failing, pak had installed its `Remotes:` (development
  reproducible and SpaDES.core) and its Imports (DEoptim, future, purrr, raster, sp,
  googledrive, ...). The action now names `reproducible@development (HEAD)` and
  `SpaDES.core@development (HEAD)` directly, so the module workflows keep the development
  versions. The Imports are no longer installed: a module that uses one of them must list
  it in `reqdPkgs`. That includes googledrive for any module that downloads from Google
  Drive, even through `prepInputs()` or a LandR helper, since reproducible and LandR have
  it only in Suggests. CRAN archived the metapackage on 2026-07-13, and each run built it
  from the CRAN archive; the action now installs what it pulled in (quickPlot,
  reproducible, SpaDES.core, SpaDES.tools) from CRAN.

- **`render-module-rmd.yaml` commits only `<module>.md`, no longer `<module>.html`.**
  The `.md` (GitHub-flavoured markdown, from `keep_md: yes`) is what a module repository
  shows; nothing used the committed `.html`. A repository that ignores `*.html`
  (canClimateData) failed at `git add` on every push, so its `.md` was never updated
  either. The render job now uploads only the `.md`, and fails if the `.Rmd` does not
  keep one. Callers that track `<module>.html` should stop tracking and ignore it.

- **Upstream PRs are installed together, so a chain installs.**
  Installing them one at a time still failed for a chain: pak checked the version the
  upper PR asks for against the lower package's GitHub branch, not the copy installed a
  step before. `install` mode now passes every copy to one `pak::pkg_install()` call,
  as `prepare` with `preinstall` already did.

- **`Depends-on:` lines are followed down a chain.**
  A PR that depends on a PR which itself depends on a third failed because only the
  first link was installed (fireSense_summary#32 -> fireSenseUtils#205 -> SpaDES.core#515).
  `install-depends-on` now reads the lines of each open referenced PR too, installs the
  deepest first, and the gate waits on all of them.

- **Windows dependency installs no longer stop on pak's system-requirement query.**
  pak cannot look up system packages on Windows ("Unknown OS ... x86_64-w64-mingw32"),
  so the lockfile step failed for any package with a dependency that lists one (LandR's
  Windows jobs, 2026-10-30). `setup-r-deps` now turns `PKG_SYSREQS` off on every
  platform except Linux.

- **macOS dependency installs no longer stop on R's Recommended packages.**
  Since R 4.6.2, Posit Package Manager's macOS index points lattice, MASS, Matrix and
  nlme at a folder with no files, so pak failed with "Failed to download lattice" for
  any package depending on one. While that is so, `setup-r-deps` pins Package Manager
  to the newest dated snapshot that is not affected, and it no longer asks pak to query
  system packages on macOS, which it cannot do ("Unknown OS").

- **System packages on Linux are cached, and a stuck job stops instead of running for hours.**
  On some runners the Ubuntu mirror serves 40-100 kB/s, and three uncapped or
  barely capped apt rounds (spatial libraries, `setup-r`, pak's system
  requirements) once took 40 minutes. The new `install-apt-packages` action keeps
  the downloaded `.deb` files and apt lists in `actions/cache`, keyed on OS,
  `ImageVersion` and the package list, with the existing capped retry.
  `install-spatial-deps` uses it (new input `extra-apt-packages`), and
  `setup-r-deps` now installs everything in two cached rounds: the spatial libraries
  plus `setup-r`'s packages before R, then the system requirements computed with
  `pak::pkg_sysreqs()` after R, with `PKG_SYSREQS=false` for `setup-r-dependencies`
  once they are in. If computing or installing them fails, pak installs them as before.
  `R-CMD-check` limits the dependency setup step (`deps-timeout-minutes`, default 60) and
  the check step (`check-timeout-minutes`, default 45); a step that hits its limit ends
  with a `Timed out` error annotation and summary line (via `report-timeout`), saying it
  was usually a slow mirror and to re-run. The job itself has a backstop `timeout-minutes`
  (default 120, above the two step limits together, so a step limit fires first). Callers change
  nothing. The defaults are well above the longest recent passing runs (a 75-minute
  dependency install, a 24-minute check), so they catch stalls, not slow packages;
  a repo can lower them. `test-coverage` installs `tmux` through
  `install-apt-packages`, since after a cache hit the apt lists may be days old.

- **An apt timeout during unpacking no longer fails every retry** (pre-existing on `main`).
  On a slow mirror the 10-minute cap could fire just after the download finished, while
  `dpkg` was unpacking. That left `dpkg` "interrupted", and the remaining attempts failed in
  seconds. Each attempt now runs `dpkg --configure -a` first, and packages are downloaded
  (`--download-only`, safe to kill and resumed by the next attempt) before they are
  installed. Fixed in `install-apt-packages` and the copies in `pkgdown-module`,
  `render-module-rmd` and `testthat-module`.

- **`install-depends-on` skips a `Depends-on:` PR that is a SpaDES module.** A module has no
  `DESCRIPTION`, so `prepare` and `install` stopped with an error and failed the caller's
  job (fireSense_summary#28 -> fireSense_spreadPredict#32). They now skip it with a note;
  package upstreams are unchanged.

- **New `install-apt-packages` action.** Installs Ubuntu packages with apt, capped and
  retried, and caches the downloaded `.deb` files and apt lists in `actions/cache`
  (keyed on OS, `ImageVersion` and the package list), so a repeat run downloads
  nothing. Nothing uses it yet; `install-spatial-deps` and `setup-r-deps` follow in a
  separate PR.

- **New `report-timeout` action.** A step that hits its `timeout-minutes` is only shown as failed;
  this emits a `Timed out` error annotation and job-summary line when the step ran for its
  limit, and nothing for an ordinary failure. Used by `R-CMD-check` (separate PR).

- **The module jobs stop after 60 minutes:** `testthat-module`, and the render and build jobs
  of `render-module-rmd` and `pkgdown-module`. A hung dependency install otherwise ran to
  GitHub's 6 h default while holding the module's concurrency group, so later runs of that
  module waited or were cancelled. Successful runs take a median 7-9 min and at most 39.

- **`render-module-rmd`'s commit job no longer fails when the branch moved after the run
  started.** It committed the render on the commit that triggered the run and rebased
  that onto the branch. When two pushes came close together (a PR merge, then a version
  bump), the first run's render landed first, and the second run's rebase conflicted
  with it in `<module>.html` and `<module>.md` on all three attempts, since both renders
  change the same or adjacent lines (version, date); the branch kept the older render.
  Each attempt now fetches the branch tip, resets to it, copies the rendered files in and
  pushes, so nothing is merged. `tests/render-commit-test.py` runs the step against a
  local repository.

- **With `depends-on-gate` off (the default), `render-module-rmd` commits its rendered
  files and `pkgdown-module` deploys its site again.** Since the gate was added both
  jobs were skipped in every run: a job-level `if:` with no status function gets
  GitHub's implicit `success()`, which is false when any upstream job was skipped, and
  the gate job is skipped by default. Both `if:`s now start with `!cancelled()` and
  check that the job they need succeeded; `tests/default-matrix-test.py` checks every
  job downstream of the gate for this.

- **Opt-in options for PRs that carry `Depends-on:` lines; nothing changes unless a
  caller sets them.** The reusable workflows `R-CMD-check`, `test-coverage`, `pkgdown`,
  `testthat-module`, `render-module-rmd` and `pkgdown-module` take
  `depends-on-virtual-bump` (resolve against a copy of each open upstream PR with its
  Version raised by one, so a floor written as the post-merge version is met; before this
  the solve failed on `reproducible (>= 3.2.1.9072)` while development was 9071) and
  `depends-on-gate` (skip the jobs while an upstream PR is pending or failed); `R-CMD-check`
  also takes `depends-on-reduced-matrix` (release on each OS while an upstream is open).
  A new reusable workflow `depends-on-rerun.yaml`, called from a scheduled caller file in
  the repository, re-runs the runs the gate skipped once the upstream is green or merged,
  using only the repository's own token. `install-depends-on` gained `mode:`
  (`prepare`, `install`, `gate`, `rerun`); the default is the old behaviour. With defaults,
  `R-CMD-check` uses the same eight legs, now passed as JSON, and each workflow shows one
  extra skipped `depends-on-gate` job. A dependent PR should write its floor as the
  upstream's post-merge version. `tests/default-matrix-test.py` checks the defaults.

- **`testthat-module` and `render-module-rmd` take a `module-dir` input**, for a
  repository that holds several modules in subfolders (PredictiveEcology/scfm keeps
  its modules in `modules/<module>/`). Both workflows assumed the module was the
  repository root, named after the repository, so such a repository could not use
  them. Empty, the default, keeps that behaviour. A repository can now call each
  workflow once per module (`examples/multi-module.caller.yaml`), so the concurrency
  group is now per workflow and module, the rendered-file artifact per module, and the render commit
  rebases before pushing, up to three times, since the other modules' commits may
  have landed first. With `module-dir`, the other modules in the same folder are linked
  beside the converted module, so a test can run it with its neighbours.

- **Dependabot now watches this repository's pins on third-party actions.**
  `.github/dependabot.yml` checks `.github/workflows/` and all nine composite action
  directories weekly. Every pin floats on a major tag -- `actions/checkout@v7`,
  `r-lib/actions/setup-r@v2` -- so patches and minor releases already arrive through
  the moving tag, and the only pull requests raised are major bumps such as checkout
  v7 to v8. The directories are named one by one because `directory: "/"` covers only
  `.github/workflows/` and an `action.yml` in the repository root -- subdirectories
  are invisible to Dependabot unless listed (dependabot/dependabot-core#6949) -- and
  they sit in a single `directories:` block under `group-by: dependency-name`, so a
  dependency used in more than one directory arrives as one pull request instead of
  one per directory. Because that list is hand-maintained and goes stale silently, a
  new `dependabot-directories` job in `self-test.yaml` fails the build when it and the
  composite action directories on disk diverge. Callers are unaffected: a `uses:`
  pinned to a branch is not a version, so `PredictiveEcology/actions/...@main` is never
  parsed as a dependency in the first place.

- **New opt-in `Depends-on:` support, via the new `install-depends-on` composite action.**
  A pull request whose description has a line `Depends-on: owner/repo#N` is now tested
  against the open PR `owner/repo#N`, installed with pak after the normal dependency
  install, so chains of dependent PRs can go green in parallel. The description is read
  through the API at run time (edit it and re-run), merged or closed PRs are skipped, and
  what was installed goes to the log and the job summary. No line, or an event other than
  `pull_request`, changes nothing. Called from `R-CMD-check`, `test-coverage`, `pkgdown`,
  `testthat-module`, `render-module-rmd` and `pkgdown-module`; callers edit nothing.
  Resolution is not transitive. A `Depends-on:` naming the PR's own repository (a stacked
  PR) is skipped, as its commits are already in the branch under test. See the README.

- **The `[skip-ci]` guard is removed from every workflow.** GitHub already skips a
  run for `[skip ci]`, `[ci skip]`, `[no ci]`, `[skip actions]` and `[actions skip]`,
  and it does so before any run starts. The hyphenated `[skip-ci]` is a local
  convention GitHub does not recognise, so honouring it needed a job-level `if:` in
  eight workflows, which could only skip the jobs once the run was already going.
  Commit messages using `[skip-ci]` will now run CI: use one of the keywords above
  instead.

- **`test-downstream.yaml`: unpinning the package under test no longer swallows the field after `Remotes:`.**
  The end of `Remotes:` was found with a field-name pattern that lacks `/`, so a following
  `Config/roxygen2/version: 8.1.0` was folded into the Remotes value and pak failed with
  "Can't find reference @development Config/roxygen2/version: 8.1.0" (reproducible#619,
  SpaDES.project job). The rewrite was still valid DCF, so the `read.dcf` check passed. The logic
  now lives in the new `unpin-remotes` composite action, uses DCF's own rule (a field starts on a
  non-empty line with no leading whitespace), and fails if any field other than `Remotes` changes
  value. `self-test.yaml` covers five fixtures.

- **`setup-r-deps`: macOS legs now take binaries from Posit Package Manager.** CRAN began serving
  newly built macOS binaries zstd-compressed in September 2026 (`knitr_1.52.tgz`, `terra_1.9-50.tgz`),
  and pak reads gzip, bzip2 and xz only, so every macOS dependency install stopped with "Cannot
  extract ..., unknown archive type" (r-lib/pak#915). `use-public-rspm: true` never applied to macOS
  outside Posit's own orgs; the action now passes `always` there. Package Manager serves the same
  versions as gzip. `use-public-rspm: false` is still honoured. Revisit when pak reads zstd.
- **`render-module-rmd.yaml` now also commits `<module>.md`, not just `<module>.html`.**
  Most module `.Rmd`s set `keep_md: yes`, so `rmarkdown::render()` already leaves a
  `<module>.md` beside the `.html` -- and that `.md` is what the repo's `README.md`
  symlinks to. The workflow uploaded and staged only the `.html`, so the rendered manual
  stayed current while the repo front page drifted: Biomass_borealDataPrep's README still
  documented `deciduousCoverDiscount` and `coverPctToBiomassPctModel` after both had been
  removed. Checked 8 caller repos: 7 set `keep_md` and ship a `.md`; the `git add` is
  guarded by `[ -f ]` and `if-no-files-found` fires only when nothing matches, so the
  eighth is unaffected.
  **Expect one large auto-commit per module** the first time each one pushes to
  `main`/`development` after this, since several `.md` files are years stale.
  Note this does not fix the badge images in those READMEs: the `.Rmd` badge chunk uses
  `normPath()`, so the `.md` carries an absolute path from whichever machine rendered it
  (currently `/home/achubaty/...`, afterwards `/home/runner/work/...`). Both are broken on
  GitHub; the fix belongs in the badge chunk that SpaDES.core's module template generates.

- **`testthat-module.yaml` and `pkgdown-module.yaml` no longer install
  SpaDES.core@development explicitly.** `install-SpaDES` installs
  `SpaDES.experiment@development`, whose `DESCRIPTION` has
  `Remotes: PredictiveEcology/SpaDES.core@development`, so a development SpaDES.core is
  already present and the step re-requested the same ref. Verified by running both
  workflows against `fireSense_SpreadFit` with the step removed (runs 34672314858 and
  34672314866): `install-SpaDES` alone produced
  `SpaDES.core 3.2.1 -> 3.2.1.9005 (GitHub: cf20da9)`, the SpaDES.core#446 merge, and the
  site built. The dependency is now implicit: if `SpaDES.experiment` drops that `Remotes:`
  entry the workflows fall back to the released SpaDES.core, which lacks
  `moduleRmdToVignette()`. A SpaDES.core release carrying it removes the coupling.

- **A job could inherit an R library linked against system libraries the runner no
  longer has.** `setup-r-dependencies` caches `$R_LIBS_USER` under an exact key plus a
  bare restore-key (`<os>-<R version>-<arch>-<cache-version>-`), and an exact-key miss --
  which is every dependency change -- restores the most recent library any job saved in
  that pool. Nothing in that key describes the *system* libraries the compiled packages
  link against, so an `sf` built against GDAL 3.11 restored onto a runner carrying GDAL
  3.8 and failed at load with `libgdal.so.37: cannot open shared object file`, long after
  a clean-looking install (CBMutils#91, `ubuntu-latest (devel)`). `terra` escaped in the
  same job only because pak happened to want a newer version and rebuilt it: one poisoned
  library, two outcomes, decided by version coincidence. `install-spatial-deps` now
  reports the installed libraries as an `abi` output (`gdal<v>-geos<v>-proj<v>`, from
  `gdal-config`/`geos-config`/`pkg-config` -- the same tools the packages' configure
  scripts consult), and `setup-r-deps` appends it to the cache version, making the
  restore-key ABI-specific. Jobs still share libraries, but only with jobs built against
  the same geospatial stack. The suffix is empty for `system-deps: false` and on Windows
  (the libraries are bundled into the R binaries there), which leaves those keys
  byte-identical, so pure-R and Windows callers keep their existing caches. Bumping
  `cache-version` is no longer the remedy for an ABI mismatch; it remains for what
  automation cannot see. The ABI probes never fail a job -- an unavailable probe yields
  an empty ABI, which reproduces the previous cache behaviour rather than going red
  across the organisation. `setup-r-deps` also gained `cache-version` and `abi` outputs,
  so what a library was keyed under is assertable rather than inferred from logs.
  Covered by a new `spatial-abi` self-test job on all three platforms.

- **New `ecosystem-test.yaml` workflow.** `self-test` runs the actions against a
  two-line fixture package, which cannot answer "does the organisation still build?" --
  the fixture has one Import, while the real consumers have deep, partly-r-universe
  dependency graphs. This workflow checks out real packages (reproducible, SpaDES.core,
  LandR, quickPlot by default) and runs them through the actions at the branch under
  test, asserting that dependency resolution completes, the cache key is ABI-specific,
  and the installed spatial stack actually loads. Dispatch it, or add the
  `ecosystem-test` label to a PR, before merging a change to `setup-r-deps` or
  `install-spatial-deps`. It also runs one real `R CMD check` (reproducible by default)
  through the production path -- `setup-r-deps` then `check-r-package` -- because an
  install-only job cannot fail the way production fails: the CBMutils failure that
  prompted this work installed cleanly and went red at check time.

- **`testthat-module.yaml`'s temporary SpaDES.core@development step did not reliably
  install development.** `install-SpaDES` already installs SpaDES.core from `development`
  (pulled in via `SpaDES.experiment`'s `Remotes:`), so the Version this step asks for is
  usually the one already installed and
  `Require::Require("PredictiveEcology/SpaDES.core@development")` printed "No packages to
  install/update", leaving whatever was there. The spec is now `@development (HEAD)`, which
  CI confirmed installs from GitHub even when the Versions are equal (fireSense_SpreadFit
  run 34638223714: plain spec skipped, `(HEAD)` fetched the requested branch) -- a version
  bump is not what makes this work. Found when `pkgdown-module.yaml`, which carries the same
  step, failed its first test.

- **New reusable workflow `pkgdown-module.yaml`**, which builds a pkgdown site for a SpaDES
  module and deploys it to `gh-pages`. A module is not a package, so it builds from the
  package rendition `SpaDES.core::convertToPackage(destinationPath = )` makes in a
  throwaway directory (as `testthat-module.yaml` does), turns `<module>.Rmd` into an
  article with `SpaDES.core::moduleRmdToVignette()`, installs the rendition -- pkgdown
  builds from an installed package, and `build_site(install = FALSE)` otherwise stops with
  "there is no package called ..." -- and runs `build_site_github_pages()`. Setup is
  `render-module-rmd.yaml`'s; build and deploy are separate jobs, so the write-scoped token
  never shares a job with the module's code. The `url` input sets a custom domain. Carries a
  temporary SpaDES.core@development step. `examples/pkgdown-module.caller.yaml` shows the
  call site. See PredictiveEcology/SpaDES-modules#40.

- **`test-coverage.yaml` uploads with `codecov/codecov-action@v7`, not `covr::codecov()`.**
  covr posts to Codecov's legacy `/upload/v2` endpoint, which only recognises
  per-repository upload tokens. Given the organisation's global upload token it answers
  404 ("Could not find a repository associated with upload token") and the step still
  passes, so a repository with no token of its own (fireSenseUtils) had green coverage
  runs that uploaded nothing. The R step now writes `cobertura.xml` with
  `covr::to_cobertura()`, and a separate step uploads it with
  `slug: ${{ github.repository }}`, which works with either kind of token.

  A failed upload now **fails the job**, except on a pull request that GitHub gives no
  secrets (a fork, Dependabot). Callers must pass `CODECOV_TOKEN` (or use
  `secrets: inherit`): Codecov no longer accepts tokenless uploads for PredictiveEcology.
  The token is now handed only to the upload step, not exported to every step of the job.

- **New reusable workflow `testthat-module.yaml`**, for running a SpaDES module's
  testthat suite. It is `render-module-rmd.yaml` with the render and commit jobs
  replaced by a test run; everything above them -- spatial system deps, the apt retry
  wrapper, `install-Require`, `install-SpaDES`, and dependency resolution straight from
  the module's own `reqdPkgs` via `SpaDES.core::packages()` -- is deliberately
  identical, so a fix to one is a fix to both. There is **no commit job**, and that
  omission is load-bearing: the workflow runs `convertToPackage()`, which rewrites a
  module and is not reversible, so nothing it produces may be pushed back.

  Three decisions worth knowing:

  * **The module is tested as a package.** A module keeps its functions inline in
    `<module>.R`, so without conversion they are only ever parsed into a `simList` and
    a test cannot call one directly. `convertToPackage(destinationPath = )` builds the
    package rendition in a throwaway directory -- the module itself is untouched -- and
    the tests then run against a real namespace, so `expect_equal(myHelper(3L), 6L)`
    works as it would in any package.
  * **A module with no tests does not fail.** Almost every module currently carries
    only the dead `newModule()` scaffolding; failing hard would paint the family red
    for the absence of tests rather than for a defect. The workflow reports "no tests"
    in the job summary and passes.
  * **Coverage goes to the job summary, not codecov.** ~28 modules with near-zero tests
    would create 28 projects reading 0-5% with no history for the `target: auto` ratchet
    to compare against, and module repositories have no `codecov.yml`. This is a choice,
    not a missing credential: the org-level `CODECOV_TOKEN` reaches module repositories,
    so uploading later needs only the secret declared and an upload step like
    `test-coverage.yaml`'s. `SpaDES.core::moduleCoverage()` reports against `<module>.R`
    rather than the generated `R/` copy. See PredictiveEcology/SpaDES.core#441.

  Carries a **temporary** step installing `PredictiveEcology/SpaDES.core@development`:
  `install-SpaDES` installs the released SpaDES.core, which does not yet have
  `convertToPackage(destinationPath = )` or `moduleCoverage()`. Drop it once a release
  carries both.

  Installs the test toolchain (`covr`, `pkgload`, `roxygen2`, `testthat`, `withr`)
  explicitly. All five are only in SpaDES.core's Suggests, so `install-SpaDES` does not
  provide them.

  `examples/testthat-module.caller.yaml` shows the call site;
  `examples/module-tests-setup.R` is a starting `tests/testthat/setup.R` for a module.

- **`revdeps-check`: two of its three inputs never worked, and the two steps
  disagreed about what they were checking.** All verified in R, not by reading:

  ```r
  isTRUE("true")                     #> FALSE  -- for every string, always
  as.difftime("30", units = "mins")  #> NA mins
  ```

  * `cranonly` was read with `isTRUE("${{ inputs.cranonly }}")`, which is `FALSE`
    for every value the template can produce. The CRAN-only branch was
    unreachable and the `else` branch always ran. Not a harmless no-op: the
    crancache key *does* interpolate `inputs.cranonly`, so setting it bought a
    separate cache namespace holding an identical revdep set. Now
    `isTRUE(as.logical(...))`.
  * `timeout` was passed to `revdep_check()` through
    `as.difftime("30", units = "mins")`. `as.difftime()` parses a character with
    `strptime(format = "%X")`, so `"30"` is not a time of day and `NA` -- no
    timeout at all -- is what has always been passed, in an action whose own
    README calls these checks "too resource intensive for standard GitHub
    runners". Now `as.numeric()` first.
  * The *Check reverse dependencies* step recomputed the revdep set
    unconditionally from `revdepcheck.extras`, ignoring `cranonly` entirely, so
    fixing the first bug alone would have populated the cache with one set and
    checked another. The crancache step now writes the list it actually used to
    `$RUNNER_TEMP/revdeps.txt` and the check step reads it.
  * `pak::pkg_install()` was called without pak necessarily being present.
    `r-lib/actions/setup-r-dependencies` leaves it on the path, which is why the
    `revdeps.yaml` reusable workflow was unaffected, but the README's standalone
    usage (plain `setup-r`) does not. Installed on demand now.

  Found in the review behind the withdrawn #29, which proposed deleting the
  action as unused. That is no longer true: `revdeps.yaml` wraps it and quickPlot
  calls that weekly, so the bugs were fixed rather than the action removed.

- **New reusable workflow `render-module-rmd.yaml`**, for SpaDES modules. Until
  now every module repository carried a hand-generated copy of this job, written
  once by `SpaDES.core::use_gha()` and never regenerated. The survey in #36 found
  74 repositories carrying it across 96 repository/branch combinations, split
  into two generations that had drifted apart: 46 combinations still on
  `ubuntu-20.04` with `actions/checkout@v2` and `r-lib/actions/setup-r@v1`, and
  50 on the newer shape pinning five actions from this repository at `@v0.2`,
  `@v0` or `@v0.0.1`. Those pins are the main thing blocking retirement of
  `v0.1`-`v0.5`. A caller now supplies its triggers and the module name; the
  pins live here. Fixes carried in by the move: the `[skip-ci]` guard tested
  `commits[0]`, the *oldest* commit in a push, and was absent entirely on pull
  requests -- it now uses `head_commit` as elsewhere (#34); the job had no
  `concurrency` group, so superseded runs were never cancelled (#30); the
  hand-written `apt-get install` had no `apt-get update`, no retries and no
  timeout, the exact shape that burned two LandWebUtils jobs for 6h on
  2026-08-19; and the commit step ran on pull requests too, where the push
  cannot succeed and failed silently every time. Rendering and committing are
  now separate jobs, as in `citation.yaml`, because rendering executes the
  module's own `.Rmd` and that must not share a job with a write-scoped token.
  Inputs: `module` (required), `r-version`, `system-deps`, `extra-apt`;

- **New reusable workflow `citation.yaml`**, which regenerates `CITATION.cff`
  from `DESCRIPTION` and `inst/CITATION`. Four repos (`reproducible`, `SpaDES`,
  `SpaDES.core`, `SpaDES.tools`) carried near-identical hand-rolled copies of
  this job; all four now call the template with **no overrides**. Two things
  this centralises. First, the `install-spatial-deps` pin: a hand-rolled caller
  names that action directly, so the four had drifted to `@v0.1`, `@v0.2` and a
  raw SHA, and every tag `v0.1`-`v0.5` still adds the `ubuntugis-unstable` PPA
  (libgdal37), ABI-incompatible with Posit's noble binaries. The action is now
  reached through `setup-r-deps`, so the pin is internal here and moves once.
  Second, a privilege split that previously existed in `SpaDES.tools` alone:
  generating the file installs and runs third-party R code, committing it needs
  a write-scoped token, and those must not share a job -- so `build` runs with
  `contents: read` and uploads an artifact, and `commit` runs with
  `contents: write` and nothing but git. Callers must grant `contents: write`
  on the calling job, since a called workflow can only reduce permissions.
  Inputs: `extra-packages`, `dependencies`, `system-deps`. `pandoc` is
  deliberately not an input -- nothing in this job renders;

- **`[skip-ci]` is now honoured by every reusable workflow**, org-wide.
  GitHub stops a run itself for its own keywords (`[skip ci]`, `[ci skip]`,
  `[no ci]`, `[skip actions]`, `[actions skip]`), but the hyphenated
  `[skip-ci]` is a PE convention it does not know about, so each caller that
  wanted it was carrying its own `if:`. Moving to a thin caller silently lost
  it. The guard now lives here, so callers do not need one.

  Note it tests `github.event.head_commit.message` -- the **tip** of the push,
  matching GitHub's own semantics. The hand-rolled versions tested
  `github.event.commits[0].message`, the *oldest* commit in the push, so a
  `[skip-ci]` on the tip of a multi-commit push used to be ignored. It is null
  on `pull_request` and `schedule`, so those always run;

- **New reusable workflow `revdeps.yaml`**, wrapping the `revdeps-check`
  composite action in the job harness callers were otherwise writing by hand
  (checkout, geospatial system libraries, R, dependency install). quickPlot and
  Require had each written their own; quickPlot's ran a three-OS matrix on
  every `pull_request`, which spends hours of runner time on a signal almost no
  PR changes. The default is a single `ubuntu-latest`/`release` leg, with
  `config` taking a JSON matrix for packages that genuinely need more.

  Inputs: `config`, `cranonly`, `quiet`, `timeout`, `extra-packages`,
  `extra-repositories`. Callers own their own triggers -- `workflow_dispatch`
  plus a weekly `schedule` is the sane default, given the composite action's
  own warning that revdep checks are too heavy for standard runners;

- **Fixed: the concurrency groups added for cancelling superseded runs
  deadlocked every caller that declared its own.** Inside a called workflow
  `github.workflow` resolves to the *caller's* workflow name, so
  `${{ github.workflow }}-${{ github.ref }}` here produced the identical key to
  the same (very common) expression in a caller. The called workflow then waited
  on a group its own parent held, and GitHub cancelled the run before any job
  started — `conclusion: failure` with zero jobs and no check runs, which does
  not look like a concurrency problem. The groups now carry a `-reusable`
  suffix, so they cannot collide. **Callers need no change**: those that declare
  their own concurrency work again untouched, and those that do not still get
  the cancellation behaviour. Affected every caller pinned to `@main` from
  2026-09-01 04:05Z until this fix;

- **New composite action `setup-r-deps`**, extracted from the `R-CMD-check`
  reusable workflow: pandoc (with retries), geospatial system libraries, R
  itself, and the dependency install with its retry fallback. A job that is not
  running `R CMD check` can now reuse the dependency setup instead of
  copy-pasting ~90 lines. `R-CMD-check.yaml` drops from 375 to ~180 lines;
- **New composite action `stage-gdrive-auth`**, extracted from the same
  workflow. The ~55-line credential-staging block was duplicated verbatim
  between `R-CMD-check.yaml` and `test-coverage.yaml`, and the two copies had
  already drifted — the diagnostic that exists to make a dropped secret visible
  was less informative in one of them;
- `R-CMD-check.yaml` gains **`cache-version`** and **`extra-repositories`**
  inputs. `cache-version` was previously unreachable, so a caller could not
  clear a poisoned dependency cache without a PR to this repo;
- the dependency **retry fallback now mirrors the primary step's `dependencies`
  and `extra-packages`**. It previously used pak's own narrower defaults and
  dropped `extra-packages` entirely, so a fallback silently checked a different
  dependency set than the one requested — and `continue-on-error: true` on the
  primary step made that invisible in the UI. It now also emits a warning when
  it fires;
- **`install-spatial-deps` no longer adds the `ubuntugis-unstable` PPA.** That
  PPA installs libgdal37, which is ABI-incompatible with the binaries in
  Posit's noble cache — the reusable workflows have refused it for months while
  this action still added it, so the org shipped two contradictory answers to
  the same question. It also now configures `PROJ_DATA` on macOS (which the
  workflows did and this action did not, so its consumers hit
  "Cannot find proj.db") and asserts the installed library versions rather than
  proceeding silently;
- **`install-Require`'s default `GitTag` is now `development`.** The default was
  `master`, a branch that no longer exists on `PredictiveEcology/Require`, so
  the default was dead code that would hard-fail if anyone relied on it.

## A note on timeouts in composite actions

`timeout-minutes` is not supported for steps inside a composite action
([actions/runner#1979](https://github.com/actions/runner/issues/1979)), and it
is not honoured on the step that *calls* one either. Three alternatives, all
used here:

1. **GNU `timeout` inside the `run:` block** — what the apt steps use. Bounds
   each command rather than the whole step. Linux/macOS only; Windows runners
   have no GNU `timeout`.
2. **An action that implements its own timeout** — composite actions may
   `uses:` other actions, so `nick-fields/retry`'s `timeout_minutes` works. Used
   for the dependency retry.
3. **`timeout-minutes` on the calling job** — a coarse backstop that kills the
   whole job, not the step.

# PredictiveEcology/actions (v0.4)

- **`GOOGLEDRIVE_AUTH` is no longer a job-level `env:`.** It is now staged to a
  file by a dedicated step placed *after* all dependency installation, and
  handed only to the step that runs the tests (`check-r-package` /
  `Test coverage`). Previously it sat in the environment of every step,
  including those that install third-party packages from GitHub;
- `GOOGLEDRIVE_AUTH` (and `CODECOV_TOKEN`) are now **declared** under
  `workflow_call.secrets`, so callers can name them explicitly instead of
  relying on `secrets: inherit`. Existing `secrets: inherit` callers keep
  working unchanged;
- the staging step accepts the secret **base64-encoded** (preferred) or as raw
  JSON. Base64 is single-line and therefore survives Windows runners, where a
  multi-line `env:` value arrives empty and silently disabled Drive-backed
  tests;
- a configured-but-unusable `GOOGLEDRIVE_AUTH` now emits a workflow **warning**
  instead of skipping silently, so "credential missing" no longer looks
  identical to "tests passed";
- `actions/checkout` v5 -> v7 and `nick-fields/retry` v3 -> v4 (both move off
  the deprecated Node.js 20 runtime);

- `R-CMD-check` reusable workflow now rebuilds from source any installed package that links `RcppParallel` but fails to load, so an `RcppParallel` TBB ABI change (e.g. 6.0.0's move to oneTBB) does not break every downstream package's CI while repositories catch up;

- added package caching to `revdeps-check` action;
- improved reporting in `revdeps-check` action;
- allow `revdeps-check` to check CRAN packages only;

# PredictiveEcology/actions (v0.3)

- fixed `revdeps-check` action to work with `r-universe` repos;

# PredictiveEcology/actions (v0.2)

- update actions using `ubuntu-latest` to work with Ubuntu 24.04;

# PredictiveEcology/actions (v0.1)

- minor tweaks to existing actions, including improved documentation;
- added `install-spatial-deps` and `revdeps-check` actions;

# PredictiveEcology/actions (v0.0)

- initial release;
- added actions `install-Require`, `install-Rmd-pkgs` and `install-SpaDES`;

