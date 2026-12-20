"""Check the packaged rules in a project that only selects Guide."""

import json
import random
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from package import build

MARKDOWN = ("example.md", "example.markdown")


class WritingGuidance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        project = tempfile.TemporaryDirectory()
        cls.addClassCleanup(project.cleanup)
        cls.root = Path(project.name)
        (cls.root / ".vale.ini").write_text(
            f"StylesPath = .vale/styles\nGrammars = python\nPackages = {build()}\n"
        )
        subprocess.run(
            ["vale", "sync", "--no-global", "--plain-progress"],
            cwd=cls.root, check=True, timeout=120,
        )

    def lint_samples(self, names, *texts):
        """Load Vale's rules once for all examples in a test."""
        with tempfile.TemporaryDirectory() as directory:
            paths = {}
            for name in names:
                paths[name] = []
                for index, text in enumerate(texts):
                    path = Path(directory) / str(index) / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(text)
                    paths[name].append(str(path))
            files = [path for group in paths.values() for path in group]
            result = subprocess.run(
                ["vale", "--no-global", "--no-exit", "--output=JSON", "--", *files],
                cwd=self.root, text=True, check=True, capture_output=True, timeout=20,
            )
        self.assertEqual(result.stderr, "")
        alerts = json.loads(result.stdout)
        self.assertFalse(alerts.keys() - set(files))
        # Vale omits clean files from its JSON report.
        for name, group in paths.items():
            yield name, *(alerts.get(path, []) for path in group)

    def lint(self, text, name="example.md"):
        (_, alerts), = self.lint_samples([name], text)
        return alerts

    def test_comment_prose(self):
        alerts = self.lint('# Read the the guide.\ntext = "Read the the value."\n', "example.py")
        self.assertEqual([(a["Line"], a["Check"]) for a in alerts], [(1, "Vale.Repetition")])

    def test_plain_markdown_at_any_depth(self):
        header = "---\ntype: Reference\ndescription: Scope.\ntags: [docs]\n---\n"
        names = ("README.md", "AGENTS.md", "a/b/README.md", "a/AGENTS.md")
        fenced = "# Guide\n\n```yaml\n" + header + "```\n"
        for name, alerts, clean in self.lint_samples(names, header + "# Guide\n", fenced):
            with self.subTest(name=name):
                self.assertEqual(
                    [(a["Check"], a["Severity"]) for a in alerts],
                    [("Guide.PlainMarkdown", "warning")],
                )
                self.assertEqual(clean, [])
        others = ("guide.md", "a/NOT-README.md", "laws/common.md")
        for name, alerts in self.lint_samples(others, header + "# Guide\n"):
            self.assertEqual(alerts, [], name)

    def test_overlapping_wording_and_repetition_checks(self):
        alerts = self.lint(
            "In order to build, make use of tools prior to release. "
            "Check the the file as needed.\n"
        )
        self.assertCountEqual(
            [(a["Check"], a["Match"], a["Severity"]) for a in alerts],
            [
                ("ai-tells.FillerPhrases", "In order to", "suggestion"),
                ("WriteSimply.PlainWords", "In order to", "suggestion"),
                ("WriteSimply.DirectVerbs", "make use of", "suggestion"),
                ("WriteSimply.PlainWords", "prior to", "suggestion"),
                ("Microsoft.Wordiness", "In order to", "suggestion"),
                ("Microsoft.Wordiness", "make use of", "suggestion"),
                ("Microsoft.Wordiness", "prior to", "suggestion"),
                ("write-good.TooWordy", "In order to", "warning"),
                ("write-good.TooWordy", "prior to", "warning"),
                ("Vale.Repetition", "the the", "error"),
                ("write-good.Illusions", "the", "warning"),
                ("Guide.Condition", "as needed", "suggestion"),
            ],
        )

    def test_acronym_definition(self):
        principle = "Keep It Simple and Straightforward (KISS)."
        names = ("laws/development.md", "guide.md")
        for name, clean, alerts in self.lint_samples(names, principle + " Use KISS.\n", "Use KISS.\n"):
            with self.subTest(name=name):
                self.assertEqual(clean, [])
                self.assertEqual([a["Check"] for a in alerts], ["Microsoft.Acronyms"])

    def test_ai_tells_in_prose_and_code(self):
        prose = "This matters because the file has public data.\n\nThe result? Success."
        code = """```sh
find . -name '*and*'
echo '**Note:**'
echo 'The result? Success.'
echo 'This matters because the file has public data.'
```

Use `**Note:**` or `This matters because` or `The result? Success.`.

Use <code>find . -name '*and*'</code>.

<pre><code>echo "The result? Success. This matters because"</code></pre>
"""
        for name, clean, alerts in self.lint_samples(MARKDOWN, code, prose):
            with self.subTest(name=name):
                self.assertEqual(clean, [])
                self.assertCountEqual(
                    [a["Check"] for a in alerts],
                    [
                        "ai-tells.Metacommentary",
                        "ai-tells.RhetoricalSelfAnswer",
                        "Microsoft.QuestionMarks",
                    ],
                )

    def test_technical_prose(self):
        (_, implementation, agent, terms, alerts), = self.lint_samples(
            ["example.md"],
            "The implementation reads files. Keep the cache small.\n",
            "The agent can run GitHub Actions.\n",
            "Only the agent can run GitHub Actions.\n",
            "There are very old files. So the job was completed by a team. "
            "Start with a clean slate. Use a API. Click the red button.\n",
        )
        self.assertEqual(implementation, [])
        self.assertEqual(agent, [])
        self.assertEqual(
            [(a["Check"], a["Match"]) for a in terms],
            [("write-good.Adverbs", "Only")],
        )
        self.assertCountEqual(
            [(a["Check"], a["Severity"]) for a in alerts],
            [
                ("ai-tells.FigurativeIdioms", "suggestion"),
                ("write-good.ThereIs", "suggestion"),
                ("write-good.E-Prime", "suggestion"),
                ("write-good.E-Prime", "suggestion"),
                ("Microsoft.Adverbs", "warning"),
                ("Microsoft.Passive", "suggestion"),
                ("Microsoft.UIVerbs", "warning"),
                ("write-good.Weasel", "suggestion"),
                ("write-good.So", "suggestion"),
                ("write-good.Passive", "suggestion"),
                ("write-good.Cliches", "suggestion"),
                ("Microsoft.AcronymArticles", "warning"),
                ("Microsoft.Color", "suggestion"),
            ],
        )

    def test_formatting(self):
        sample = (
            "Start at 9pm on July first. Copy 10000 files. Firstly, open the file(s). "
            "Run from 3 PM–5 PM. Do not walk five meters.\n"
        )
        corrected = (
            "Start at 9 PM on July 1. Copy 10,000 files. First, open the files. "
            "Run from 3 PM to 5 PM. Don't walk 5 meters.\n"
        )
        for name, alerts, clean in self.lint_samples(MARKDOWN, sample, corrected):
            with self.subTest(name=name):
                self.assertCountEqual(
                    [(a["Check"], a["Severity"]) for a in alerts],
                    [(rule, "suggestion") for rule in (
                        "ai-tells.SequencingMarkers", "ai-tells.EmDashUsage",
                        "Microsoft.AMPM", "Microsoft.DateNumbers", "Microsoft.NumberCommas",
                        "Microsoft.Ordinal", "Microsoft.Plurals", "Microsoft.RangeTime",
                        "Microsoft.Contractions", "Microsoft.Units",
                    )],
                )
                self.assertEqual(clean, [])

    def test_skill_name_vocabulary(self):
        alerts = self.lint(
            "---\nname: delve\ndescription: Invoke on explicit request.\n"
            "disable-model-invocation: true\n---\n\nRead the project files.\n",
            name="skills/delve/SKILL.md",
        )
        self.assertEqual(
            [(a["Check"], a["Match"]) for a in alerts],
            [("ai-tells.OverusedVocabulary", "delve")],
        )

    def test_skill_checks(self):
        sample = (
            "---\nname: Bad name\ndescription: I " + "x" * 1025 + "\n---\n"
            "Handle errors. Please read docs\\intro\\page.md.\n"
        )
        prose = self.lint(sample, name="skills/demo/guide.md")
        self.assertEqual([a["Check"] for a in prose], ["Microsoft.FirstPerson"])
        corrected = (
            "---\nname: project-bootstrap\ndescription: Invoke on explicit request.\n"
            "disable-model-invocation: true\n---\n\nRead the project files.\n"
        )
        for name, alerts, clean in self.lint_samples(("SKILL.md", "skills/demo/SKILL.md"), sample, corrected):
            with self.subTest(name=name):
                self.assertCountEqual(
                    [(a["Check"], a["Severity"]) for a in alerts],
                    [
                        ("Prompts.SkillName", "error"),
                        ("Prompts.Frontmatter", "error"),
                        ("Prompts.ThirdPerson", "error"),
                        ("Microsoft.FirstPerson", "warning"),
                        ("Prompts.Paths", "error"),
                        ("Prompts.Imperative", "warning"),
                        ("Prompts.Trigger", "warning"),
                        ("Prompts.Vague", "warning"),
                    ],
                )
                self.assertEqual(clean, [])

    def test_suggestions(self):
        sample = """The following five
commands are available.

Replace REVISION in both examples.

All 3 files appear below.

## Used by

## Consumers

## Dependent projects
"""
        for name, alerts in self.lint_samples(MARKDOWN, sample):
            with self.subTest(name=name):
                self.assertCountEqual(
                    [(a["Check"], a["Match"]) for a in alerts],
                    [
                        ("ai-tells.CataphoricForecasting", "The following five"),
                        ("Guide.ListTotal", "The following five\ncommands"),
                        ("Guide.ListTotal", "both examples"),
                        ("Guide.ListTotal", "All 3 files"),
                        ("write-good.E-Prime", "are"),
                        ("Microsoft.SpelledNumbers", "3 files"),
                        ("Guide.Consumers", "Used by"),
                        ("Guide.Consumers", "Consumers"),
                        ("Guide.Consumers", "Dependent projects"),
                    ],
                )
                for alert in alerts:
                    self.assertEqual(alert["Severity"], "suggestion")
                    self.assertFalse(alert["Action"]["Name"])

    def test_requirements_prose_and_code(self):
        sample = """---
title: The following five commands
---

The following two approvals are mandatory.
Both files are required.
All three steps must succeed.
Retry at most 5 times.

## How the queue is used by the worker

The queue is used by the worker to retry failed jobs.
Replace REVISION in each example.
The phrase `both examples` appears in the sample.

```markdown
## Used by
The following seven commands are available.
```
"""
        self.assertCountEqual(
            [(a["Check"], a["Match"]) for a in self.lint(sample)],
            [
                ("ai-tells.CataphoricForecasting", "The following five"),
                ("ai-tells.CataphoricForecasting", "The following two"),
                ("ai-tells.ExplainerHeadings", "How the queue is"),
                ("Microsoft.Passive", "are required"),
                ("Microsoft.Passive", "is used"),
                ("Microsoft.Passive", "is used"),
                ("Microsoft.SpelledNumbers", "5 times"),
                ("Microsoft.Vocab", "sample"),
                ("write-good.E-Prime", "are"),
                ("write-good.E-Prime", "are"),
                ("write-good.E-Prime", "is"),
                ("write-good.E-Prime", "is"),
                ("write-good.Passive", "are required"),
                ("write-good.Passive", "is used"),
                ("write-good.Passive", "is used"),
            ],
        )

    def test_guide_verification(self):
        stamp = "Verified `2026-12-20T08:30:00Z` on commit `" + "a" * 40 + "`."
        version = "Verified `2024-02-29T12:34:56Z` on version `v2.1.0-rc.1`."

        def page(kind, line):
            return f"---\ntitle: Export\ntype: {kind}\n---\n# Export\n\n{line}\n"

        valid = [
            page("Tutorial", stamp).replace("\n", "\r\n"),
            page("Recipe", "Choose a provider."), page("Guide", "Explain the options."),
            page("Procedure", stamp.replace("a" * 40, "b" * 64)), page("How-to", version),
            "---\ntype: How-to\n---\n" + stamp + "\n", "# Overview\n",
            f"# Example\n\n```md\n{page('How-to', stamp)}```\n",
        ]
        invalid = [
            "```md\n" + stamp + "\n```", f"<!-- {stamp} -->", stamp + "\n" + stamp, "    " + stamp,
            stamp.replace("12-20", "02-29"), stamp.replace("12-20", "04-31"),
            stamp.replace("T08:30:00Z", ""), stamp.replace("08:", "24:"),
            stamp.replace("Z", ""), stamp.replace("a" * 40, "abcdef"),
            stamp.replace("a" * 40, "g" * 40), stamp.replace("commit", "branch"),
            stamp.split(" on ")[0], stamp.split(" on ")[0] + " on version ``.",
            stamp.split(" on ")[0] + " on version `latest`.",
        ]
        bad = [page(kind, "") for kind in ("Quickstart", "How-to", "Tutorial", "Procedure")]
        bad.extend(page("Quickstart", line) for line in invalid)
        for name, *groups in self.lint_samples(MARKDOWN, *valid, *bad):
            for text, alerts in zip(valid + bad, groups, strict=True):
                with self.subTest(name=name, text=text):
                    checks = [a["Severity"] for a in alerts if a["Check"] == "Guide.Verified"]
                    self.assertEqual(checks, [] if text in valid else ["warning"])


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else secrets.randbits(32)
    print(f"Seed {seed}", flush=True)
    cases = list(unittest.defaultTestLoader.loadTestsFromTestCase(WritingGuidance))
    random.Random(seed).shuffle(cases)
    result = unittest.TextTestRunner().run(unittest.TestSuite(cases))
    sys.exit(not result.wasSuccessful())
