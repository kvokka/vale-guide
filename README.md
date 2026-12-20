# Shared writing checks

[Guide](styles/Guide/) checks wording, headings, list counts, and Markdown front matter.
The [package configuration](.vale.ini) selects checks for prose, source comments,
and agent skills. It pins the styles it uses, including ai-tells.

## Project setup

Pin the [release](https://github.com/kvokka/vale-guide/releases) in the project's
`.vale.ini`. Replace the version and digest with the values from the same release.

```ini
StylesPath = .vale/styles
Packages = https://github.com/kvokka/vale-guide/releases/download/VERSION/Guide.zip#sha256:DIGEST
```

Set `Grammars` for the project's source languages. Ignore `.vale/styles/` in Git.
Run `vale sync` and then `vale .`. Remove separate pins and settings for styles
that Guide supplies. Project settings can override the package defaults.

## Verification records

[Guide.Verified](styles/Guide/Verified.yml) checks Markdown pages with a front matter
`type` of `How-to`, `Tutorial`, `Quickstart`, or `Procedure`. After running the steps,
put the completion time in Coordinated Universal Time (UTC) and tested version below the title.

```markdown
Verified `2026-04-23T15:30:00Z` on version `2.4.1`.
```

For an unversioned build, use `on commit` followed by the full lowercase hash
in backticks. General advice and abstract recipes can omit the record.
Vale checks the format. Verify the outcome yourself.

## Change a check

Keep shared settings, rules, scripts, and [examples](test_guide.py) here.
Run `mise install` and `mise run check`. The [build](package.py) writes
`Guide.zip` and prints its `sha256` digest. The tests install that archive
in a temporary project. To repeat a run, pass the printed seed to
`mise run check`.

Publish the tested archive from the tagged commit. Include the digest in
the release notes so projects can pin the download.

## Dependency updates

Each Monday, [Renovate](renovate.json) checks the style packages in
`.vale.ini` and the tools in `mise.toml`. For each style update it opens
a pull request with the new release address and the matching archive digest.
[Dependabot](.github/dependabot.yml) checks GitHub Actions weekly.

To run Renovate between scheduled checks, select **Update dependencies**
in GitHub Actions and run it on the default branch. The [workflow](.github/workflows/dependencies.yml)
uses the repository token. In the repository settings, open **Actions** >
**General** > **Workflow permissions**. Enable
`Allow GitHub Actions to create and approve pull requests`.
Approve the test run if GitHub requests it. Review the package tests before
merging. Projects receive the new styles when they adopt the next Guide release.
