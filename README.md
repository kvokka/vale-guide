# Shared writing checks

[Guide](styles/Guide/) checks wording, headings, list counts, and Markdown front matter.
The owner set its aim: text passes on the point briefly and exactly. It isn't literary writing.
The [package configuration](.vale.ini) selects checks for prose, source comments,
and agent skills, and pins the styles they come from.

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

## Judge a rule

Run a new rule on real documents and fix what it reports. Keep it if the usual fix does one of these:

- Cuts words or swaps them for a shorter equivalent.
- Replaces a vague instruction or praise with a condition, fact, or figure.
- Repairs something that misleads a reader or breaks a tool, such as invalid front matter.

Drop it if the fix adds words, only moves them, or often hits exact technical terms.
Leave to reviewers what depends on meaning.

Two rules must not report the same words. To take part of a list from another style, extend its rule in
[Guide](styles/Guide/), as [Guide.Praise](styles/Guide/Praise.yml) does, and leave the original off.
Name each rule from ai-tells, Microsoft, and Prompts in the configuration.
Add a text it reports and a short form that passes to the [tests](test_guide.py).

## Change a check

Keep shared settings, rules, scripts, and [examples](test_guide.py) here.
Run `mise install` and `mise run check`. The [build](package.py) writes
`Guide.zip` and prints its `sha256` digest. The tests install that archive
in a temporary project. To repeat a run, pass the printed seed to
`mise run check`.

To release, merge the pull request `chore(main): release` that the
[shared workflow](https://github.com/kvokka/gh-workflows#releases) keeps open. Only the owner decides on that merge.
The workflow tests that commit and publishes its `Guide.zip`. GitHub shows the `sha256` digest
next to the file on the release page.

## Dependency updates

The [Renovate GitHub App](https://github.com/apps/renovate) tracks Vale styles,
tools in `mise.toml`, and GitHub Actions. It can create and update branches
each day from 00:00 to 03:00 Coordinated Universal Time (UTC).
The app controls how often it runs.
The [configuration](renovate.json) pairs each style release with the
digest of its ZIP archive. Review the package tests before merging.
Projects receive updated styles when they adopt the next Guide release.
