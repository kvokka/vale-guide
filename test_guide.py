"""Check the packaged rules in a project that only selects Guide."""

import json
import random
import re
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

    def checks(self, *texts, name="example.md"):
        """Pair each text with the rules and words that Vale reports in it."""
        (_, *groups), = self.lint_samples([name], *(text + "\n" for text in texts))
        for text, alerts in zip(texts, groups, strict=True):
            yield text, [(a["Check"], a["Match"]) for a in alerts]

    def test_padding_and_the_short_form_beside_it(self):
        """Each pair holds a text to report and its short form, which must pass."""
        cases = {
            "Guide.Opener": ("This page describes the cache.", "The cache holds built files."),
            "Guide.OpeningCliche": ("When it comes to caches, size counts.", "Size counts for caches."),
            "Guide.Filler": ("Note that the cache expires.", "The cache expires. The very first run fills it."),
            "Guide.Wordy": ("Run it in addition to the build.", "Run it besides the build."),
            "Guide.DirectVerb": ("The key is used to sign tags.", "The key signs tags. The key used to sign tags expires."),
            "Guide.ThereIs": ("There are two hooks that check links.", "Two hooks check links. There is no `provider` key."),
            "Guide.Recap": ("In summary, the job stops.", "The job stops. Use a field to summarize the state."),
            "Guide.Restatement": ("In other words, the job stops.", "The job stops. The same goes for a deleted project."),
            "Guide.Condition": ("Restart the server as appropriate.", "Restart the server after an update."),
            "Guide.Praise": ("The cache is seamless.", "The cache loads dynamic libraries."),
            "ai-tells.WrapUpHeadings": ("## Final Thoughts", "## Limits"),
            "ai-tells.SelfReference": ("As mentioned above, the job stops.", "The job stops."),
            "ai-tells.EmptyPadding": ("Read the various files.", "Read the files."),
            "ai-tells.VagueAttributions": ("Experts say the cache helps.", "The cache saves 3 seconds."),
            "Prompts.Imperative": ("You should run the tests.", "Run the tests."),
            "WriteSimply.SentenceLength": ("The job reads" + " one file and" * 12 + " stops.", "The job reads 12 files and stops."),
        }
        bad, good = zip(*cases.values(), strict=True)
        for rule, (text, found) in zip(cases, self.checks(*bad), strict=True):
            with self.subTest(text=text):
                self.assertEqual([check for check, _ in found], [rule])
        for text, found in self.checks(*good):
            with self.subTest(text=text):
                self.assertEqual(found, [])

    def test_short_statements_pass(self):
        """Earlier releases reported each of these, and the usual fix added words or only moved them."""
        texts = (
            "Its name is the hostname. The pin is used by CI and was added by hand.",
            "The proxy needs no key. Nothing cleans the folder. Only the owner merges.",
            "The mount is read-only. So a restart loses it. The socket stays open.",
            "mise installs the tools, prints the seed, and stops a slow test.",
            "**Why:** Compose mounts it. Do not add a second set; one is enough.",
            "The agent runs MCP servers, e.g. fnox, and therefore reads the URL.",
            "The hook holds the lock. It is short. It works on several hosts.",
            "Set a limit, such as to exclude large files. For example, use 9 MB.",
            "## CI and MCP servers",
        )
        for text, found in self.checks(*texts):
            with self.subTest(text=text):
                self.assertEqual(found, [])

    def test_each_place_has_one_finding(self):
        """Two rules must not report the same words, whatever list of a style a phrase comes from."""
        phrases = {"it is important to note that", "please note that", "as needed", "if appropriate"}
        entry = re.compile(r"""^  (?:- )?['"]?([A-Za-z][A-Za-z' -]+?)['"]?(?:: .*)?$""")
        for style in ("Guide", "Prompts", "WriteSimply", "ai-tells"):
            for rule in (self.root / ".vale/styles" / style).glob("*.yml"):
                phrases.update(m[1] for m in map(entry.match, rule.read_text().splitlines()) if m)
        self.assertGreater(len(phrases), 1000)
        text = "\n\n".join(f"The tool runs {phrase} tests here." for phrase in sorted(phrases))
        opening = "\n\n".join(f"{phrase[0].upper()}{phrase[1:]}, the tool runs." for phrase in sorted(phrases))
        doubles = set()
        for name, *groups in self.lint_samples(("example.md", "SKILL.md"), text, opening):
            for alerts in groups:
                # A long sentence is a finding of its own at its first word.
                found = [a for a in alerts if a["Check"] != "WriteSimply.SentenceLength"]
                found.sort(key=lambda alert: (alert["Line"], alert["Span"]))
                doubles.update(
                    (name, first["Check"], second["Check"], first["Match"], second["Match"])
                    for first, second in zip(found, found[1:])
                    if first["Line"] == second["Line"] and second["Span"][0] <= first["Span"][1]
                )
        self.assertEqual(sorted(doubles), [])

    def test_repeated_and_overlapping_words(self):
        alerts = self.lint("In order to build, make use of tools prior to release. Check the the file as needed.\n")
        self.assertCountEqual(
            [(a["Check"], a["Match"], a["Severity"]) for a in alerts],
            [
                ("Guide.Wordy", "In order to", "suggestion"),
                ("WriteSimply.DirectVerbs", "make use of", "suggestion"),
                ("Guide.Wordy", "prior to", "suggestion"),
                ("Vale.Repetition", "the the", "error"),
                ("Guide.Condition", "as needed", "suggestion"),
            ],
        )

    def test_prose_and_code(self):
        prose = "This matters because the file has public data.\n\nThe result? Success."
        code = """```sh
echo 'The result? Success.'
echo 'This matters because the file has public data.'
```

Use `This matters because` or `The result? Success.`.

<pre><code>echo "The result? Success. This matters because"</code></pre>
"""
        for name, clean, alerts in self.lint_samples(MARKDOWN, code, prose):
            with self.subTest(name=name):
                self.assertEqual(clean, [])
                self.assertCountEqual(
                    [a["Check"] for a in alerts], ["Guide.Filler", "ai-tells.RhetoricalSelfAnswer"],
                )

    def test_mistakes_that_mislead(self):
        cases = (
            ("Use a API.", ["Microsoft.AcronymArticles"]), ("Use an API.", []),
            ("Click the red button.", ["Microsoft.Color"]), ("Click **Delete**.", []),
            ("![](a.png)", ["Microsoft.AltText"]), ("![Job list](a.png)", []),
            ("Stop on 03/04/2027.", ["Microsoft.DateOrder"]), ("Stop on 2027-04-03.", []),
        )
        for (text, found), (_, expected) in zip(self.checks(*(c[0] for c in cases)), cases, strict=True):
            with self.subTest(text=text):
                self.assertEqual([check for check, _ in found], expected)

    def test_skill_name_vocabulary(self):
        alerts = self.lint(
            "---\nname: delve\ndescription: Invoke on explicit request.\n"
            "disable-model-invocation: true\n---\n\nRead the project files.\n",
            name="skills/delve/SKILL.md",
        )
        self.assertEqual(
            [(a["Check"], a["Match"]) for a in alerts],
            [("Guide.Praise", "delve")],
        )

    def test_skill_checks(self):
        sample = (
            "---\nname: Bad name\ndescription: I " + "x" * 1025 + "\n---\n"
            "Handle errors. Please read docs\\intro\\page.md.\n"
        )
        prose = self.lint(sample, name="skills/demo/guide.md")
        self.assertEqual([(a["Check"], a["Severity"]) for a in prose], [("Prompts.Imperative", "suggestion")])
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
                        ("Prompts.Paths", "error"),
                        ("Prompts.Imperative", "warning"),
                        ("Prompts.Trigger", "warning"),
                        ("Guide.Vague", "warning"),
                    ],
                )
                self.assertEqual(clean, [])

    def test_counts_and_consumers(self):
        sample = """---
title: The following five commands
---

The following five
commands are available. All 3 files appear below.

The following two approvals are mandatory. Both files are required.
All three steps must succeed. Retry at most 5 times.

## Used by

## Consumers

## Dependent projects

## How the queue is used by the worker

```markdown
## Used by
The following seven commands are available.
```
"""
        for name, alerts in self.lint_samples(MARKDOWN, sample):
            with self.subTest(name=name):
                self.assertCountEqual(
                    [(a["Check"], a["Match"], a["Severity"]) for a in alerts],
                    [
                        ("Guide.ListTotal", "The following five\ncommands", "suggestion"),
                        ("Guide.ListTotal", "All 3 files", "suggestion"),
                        ("Guide.Consumers", "Used by", "suggestion"),
                        ("Guide.Consumers", "Consumers", "suggestion"),
                        ("Guide.Consumers", "Dependent projects", "suggestion"),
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
