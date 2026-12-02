import re
import tomllib
import unittest
from datetime import timedelta
from pathlib import Path

from vesper import VesperError, contract, settings
from tests.helpers import CONTRACT, WithFolder

DOCUMENTS = Path(__file__).parent.parent
TOML_BLOCK = re.compile(r"```toml\n(.*?)```", re.DOTALL)


class Reading(WithFolder):
    def test_reads_a_projects_file(self):
        found = contract.load(self.project(), self.env)
        self.assertEqual(found.labels["ready"], "agent-ok")
        self.assertEqual(found.verify["live"].longest, timedelta(minutes=10))
        self.assertTrue(found.verify["live"].exclusive)
        self.assertFalse(found.verify["quick"].exclusive)
        self.assertEqual(found.done[0].needs, ("quick",))
        self.assertEqual(found.gives, {"limits": {"issues-per-run": 2}, "finish": {"trial": True}})

    def test_the_least_a_project_must_write(self):
        least = ('contract = 1\n[labels]\nready = "a"\nclaimed = "b"\nprepared = "c"\nhands-off = "d"\n')
        found = contract.load(self.project(least), self.env)
        self.assertEqual(found.verify, {})
        self.assertEqual(found.done, ())
        self.assertEqual(found.gives, {"limits": {}})
        # With nothing more said, the settings stay as they come: a trial, nothing merged.
        self.assertTrue(settings.load(found.gives, env=self.env).trial)

    def test_a_path_given_through_the_environment(self):
        text = CONTRACT.replace("[labels]", 'reads = ["${ELSEWHERE}/source"]\nnever = ["${KEEP_OUT}"]\n[labels]', 1)
        text = text.replace('guide = ["GUIDE.md"]\n\nreads', 'guide = ["GUIDE.md"]\nreads')
        project = self.project(text)
        found = contract.load(project, {**self.env, "ELSEWHERE": "/far", "KEEP_OUT": "/data"})
        self.assertEqual(found.reads, ("/far/source",))
        self.assertEqual(found.never, ("/data",))
        with self.assertRaisesRegex(VesperError, "environment variable KEEP_OUT is not set"):
            contract.load(project, {**self.env, "ELSEWHERE": "/far"})


class Refusals(WithFolder):
    def refused(self, text, saying):
        with self.assertRaisesRegex(VesperError, saying):
            contract.load(self.project(text), self.env)

    def test_no_file(self):
        with self.assertRaisesRegex(VesperError, "no such file"):
            contract.load(self.folder, self.env)

    def test_the_earlier_form_is_named_for_what_it_is(self):
        project = self.project("contract: 1\n", name="vesper.yml")
        with self.assertRaisesRegex(VesperError, "written in TOML and named vesper.toml"):
            contract.load(project, self.env)

    def test_another_contract(self):
        self.refused(CONTRACT.replace("contract = 1", "contract = 2"), "reads contract 1")

    def test_a_label_left_out(self):
        self.refused(CONTRACT.replace('claimed = "taken"\n', ""), "labels.claimed: is missing")

    def test_one_label_for_two_things(self):
        self.refused(CONTRACT.replace('claimed = "taken"', 'claimed = "agent-ok"'), "more than one thing")

    def test_a_key_vesper_does_not_know(self):
        self.refused(CONTRACT.replace("[labels]", 'colour = "red"\n[labels]', 1), "colour: is not a key")
        self.refused(CONTRACT.replace('ready = "agent-ok"', 'ready = "agent-ok"\nredy = "x"'), "labels.redy")

    def test_what_is_personal_has_no_place_in_a_project(self):
        self.refused(CONTRACT + '\n[[windows]]\nname = "night"\n', "windows: is the maintainer's alone")
        self.refused(CONTRACT + '\n[[projects]]\npath = "/p"\n', "projects: is the maintainer's alone")

    def test_what_is_not_a_projects_to_set(self):
        self.refused(CONTRACT + 'claim-lapses-after = "1h"\n', "limits.claim-lapses-after: is not for a project")
        self.refused(CONTRACT + '\n[tiers]\nlight = { harness = "h", model = "m" }\n', "tiers: is not for a project")

    def test_a_verification_without_its_longest_time(self):
        self.refused(CONTRACT.replace('longest = "5m"\n', ""), "verify.quick.longest: is missing")

    def test_done_needing_a_verification_that_is_not_there(self):
        self.refused(CONTRACT.replace('needs = ["quick"]', 'needs = ["thorough"]'), "names the verification 'thorough'")


class WhatTheDocumentsShow(WithFolder):
    """The documents are what a project copies from, so what they show must be readable."""

    def test_the_contracts_own_example_is_a_file_vesper_can_read(self):
        text = (DOCUMENTS / "docs" / "project-contract.md").read_text(encoding="utf-8")
        example = TOML_BLOCK.search(text)[1]
        found = contract.load(self.project(example), {**self.env, "VENDOR_SOURCE": "/v", "PRODUCTION_DATA": "/d"})
        self.assertEqual(sorted(found.verify), ["clean", "everything", "live", "quick"])
        self.assertEqual(found.done[0].never_touching, ("src/billing/**", "docs/rules/**"))
        self.assertEqual(found.prepared, ("feature", "improvement"))
        self.assertEqual(sorted(found.labels), sorted(contract.LABELS_NEEDED + contract.LABELS_IF_USED))

    def test_every_block_of_toml_in_the_documents_is_toml(self):
        blocks = 0
        for document in [DOCUMENTS / "README.md", *sorted((DOCUMENTS / "docs").glob("*.md"))]:
            for block in TOML_BLOCK.findall(document.read_text(encoding="utf-8")):
                blocks += 1
                try:
                    tomllib.loads(block)
                except tomllib.TOMLDecodeError as error:
                    self.fail(f"{document.name}: {error}\n{block}")
        self.assertGreater(blocks, 0)
