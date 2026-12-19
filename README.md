# RepoReady

Check a local project before you publish it.

One offline command reads your git-tracked files and tells you what is missing or risky: README, license,
dependency manifest, tests, CI, `.gitignore`, tracked `.env` files, likely secrets, large files and unresolved
merge conflicts.

No network, no upload and no dependencies: everything runs locally on the Python standard library.

## Install

```bash
python -m pip install -e .
```

Or run it without installing:

```bash
python -m repoready scan .
```

## Usage

```bash
repoready scan                      # check the current directory
repoready scan path/to/project      # check another project
repoready scan --format json        # machine-readable report
repoready scan --output report.md   # write the report to a file
repoready scan --strict             # warnings also exit with 1
repoready scan --max-file-mb 5      # lower the large-file threshold
```

Example output:

```markdown
# RepoReady report

- Project: `C:\dev\myproject`
- Checked: 2026-01-01T12:00:00Z
- Result: **WARN** (6 pass, 2 warn, 0 fail)

| Status | Check | Detail | Suggested fix |
| --- | --- | --- | --- |
| PASS | README | README.md present (1204 characters). |  |
| WARN | License | No license file at the project root. | Choose a license ... |
```

## What it checks

| Check | Looks for | Fails when |
| --- | --- | --- |
| README | `README*` at the root, at least a few hundred characters | missing |
| License | `LICENSE`/`COPYING`/`LICENCE` | never (warning) |
| Dependency manifest | `pyproject.toml`, `requirements.txt`, `package.json`, `go.mod`, ... | never (warning) |
| Tests | test files or a `tests/` directory | never (warning) |
| Continuous integration | `.github/workflows/*.yml`, `.gitlab-ci.yml`, ... | never (warning) |
| Git ignore | `.env`, virtualenv and cache entries | never (warning) |
| Environment file tracked | tracked `.env` (examples excluded) | yes |
| Likely secrets | private keys, AWS/GitHub/Slack/Google tokens, generic `key = "..."` | yes |
| Large files | tracked files above `--max-file-mb` | never (warning) |
| Merge conflict markers | lines starting with `<<<<<<<` and `>>>>>>>` around a `=======` | yes |

Secret values are never printed: the report shows the file, line and pattern name only.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | no failures |
| 1 | at least one failure (or a warning with `--strict`) |
| 2 | the path is not a directory |

## Development

```bash
python -m unittest discover -s tests -v
```

## Limitations

- Only git-tracked files are checked; ignored and untracked files are skipped on purpose.
- Secret detection is pattern-based: it catches common formats, not every secret, and can be wrong.
- The current tree is checked, not the git history.

## License

MIT, see [LICENSE](LICENSE).
