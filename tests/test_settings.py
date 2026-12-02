import re
import unittest
from pathlib import Path

from vesper import VesperError, settings
from vesper.reading import read_toml
from tests.helpers import WithFolder


class Layers(WithFolder):
    def test_the_defaults_stand_by_themselves(self):
        found = settings.load(env=self.env)
        self.assertEqual(found.lead.said(), "claude-code, opus")
        self.assertIsNone(found.lead_steps_up_to)
        self.assertEqual(found.reviewer.said(), "claude-code, opus")
        self.assertEqual(found.limits.issues_per_run, 3)
        self.assertTrue(found.trial)
        self.assertEqual(found.windows, ())
        self.assertIsNone(found.own_file)

    def test_the_maintainers_own_replace_only_what_they_give(self):
        own = self.own('settings = 1\n[roles]\nlead = { steps-up-to = "strongest" }\n'
                       'reviewer = { harness = "other", model = "m", effort = "high" }\n'
                       '[limits]\nissues-per-run = 1\n')
        found = settings.load(env=self.env, own_file=own)
        self.assertEqual(found.limits.issues_per_run, 1)
        self.assertEqual(found.limits.runs_before_handing_back, 3)
        self.assertEqual(found.reviewer.said(), "other, m, effort high")
        self.assertEqual(found.lead.said(), "claude-code, opus")
        self.assertEqual(found.lead_steps_up_to, "strongest")
        self.assertEqual(found.own_file, str(own))

    def test_a_project_sets_only_what_a_project_may(self):
        gives = {"limits": {"issues-per-run": 7, "minutes-per-issue": 1}, "finish": {"trial": False}}
        found = settings.load(gives, env=self.env)
        self.assertEqual(found.limits.issues_per_run, 7)
        self.assertEqual(found.limits.minutes_per_issue, 90)
        self.assertFalse(found.trial)
        self.assertEqual(found.project_gave, ("limits.issues-per-run", "finish.trial"))

    def test_the_project_comes_after_the_maintainer(self):
        own = self.own("[limits]\nissues-per-run = 1\n")
        found = settings.load({"limits": {"issues-per-run": 5}}, env=self.env, own_file=own)
        self.assertEqual(found.limits.issues_per_run, 5)

    def test_the_example_is_a_file_vesper_can_read(self):
        example = Path(settings.defaults_text()[0]).with_name("settings.example.toml")
        found = settings.load(env=self.env, own_file=example)
        self.assertEqual([window.name for window in found.windows], ["night", "working-day"])
        self.assertFalse(found.windows[1].on)
        self.assertEqual(found.projects[0].windows, ("night",))

    def test_settings_named_and_not_there_are_a_mistake(self):
        with self.assertRaisesRegex(VesperError, "no such file"):
            settings.load(env={**self.env, "VESPER_SETTINGS": str(self.folder / "nowhere.toml")})

    def test_where_the_maintainers_own_are_looked_for(self):
        self.assertEqual(settings.own_path({"VESPER_SETTINGS": "x.toml"}), Path("x.toml"))
        self.assertEqual(settings.own_path({"APPDATA": "a"}, "win32"), Path("a/vesper/settings.toml"))
        self.assertEqual(settings.own_path({"XDG_CONFIG_HOME": "c"}, "linux"), Path("c/vesper/settings.toml"))


class Refusals(WithFolder):
    def refused(self, text, saying):
        with self.assertRaisesRegex(VesperError, saying):
            settings.load(env=self.env, own_file=self.own(text))

    def test_a_key_vesper_does_not_know(self):
        self.refused("[limits]\nisues-per-run = 2\n", "limits.isues-per-run: is not a key Vesper knows")
        self.refused('window = "night"\n', "window: is not a key")

    def test_a_value_of_the_wrong_kind(self):
        self.refused('[limits]\nissues-per-run = "two"\n', "must be a whole number")
        self.refused("[limits]\nissues-per-run = true\n", "must be a whole number")
        self.refused("[limits]\nissues-per-run = 0\n", "must be 1 or more")
        self.refused('[limits]\nclaim-lapses-after = "a day"\n', "a length of time")
        self.refused('[report]\nsend = "pigeon"\n', "must be one of none, mail, issue")

    def test_everything_wrong_is_said_at_once(self):
        with self.assertRaises(VesperError) as caught:
            settings.load(env=self.env, own_file=self.own('nonsense = 1\n[limits]\nissues-per-run = "x"\n'))
        self.assertIn("nonsense", str(caught.exception))
        self.assertIn("issues-per-run", str(caught.exception))

    def test_tiers_and_helpers_are_no_longer_settings(self):
        self.refused('[roles]\nlead = { tier = "heavy" }\n', "roles.lead.tier: is not a key")
        self.refused('[tiers]\nlight = { harness = "h", model = "m" }\n', "tiers: is not a key")
        self.refused('[helpers]\nlight = { model = "m" }\n', "helpers: is not a key")

    def test_a_role_changed_in_part_keeps_the_rest(self):
        found = settings.load(env=self.env, own_file=self.own('[roles.reviewer]\nmodel = "another"\n'))
        self.assertEqual(found.reviewer.said(), "claude-code, another")

    def test_a_window_badly_written(self):
        self.refused('[[windows]]\nname = "n"\ndays = ["monday"]\nfrom = "02:00"\nuntil = "08:00"\n', "is not a day")
        self.refused('[[windows]]\nname = "n"\ndays = ["mon"]\nfrom = "2am"\nuntil = "08:00"\n', "a time of day")
        self.refused('[[windows]]\nname = "n"\ndays = ["mon"]\nfrom = "02:00"\n', "until: is missing")

    def test_a_project_given_a_window_that_is_not_there(self):
        self.refused('[[projects]]\npath = "/p"\nwindows = ["night"]\n', "no such window")

    def test_what_a_worker_may_run_is_listed_or_any(self):
        self.refused('[[projects]]\npath = "/p"\ncommands = "everything"\n', "must be one of listed, any")

    def test_another_form_of_the_settings(self):
        self.refused("settings = 2\n", "reads form 1")

    def test_a_file_that_is_not_toml(self):
        self.refused("limits:\n  issues-per-run: 2\n", "is not valid TOML")


class WhatShips(unittest.TestCase):
    def setUp(self):
        self.file, self.text = settings.defaults_text()

    def test_the_defaults_hold_nothing_personal(self):
        data = read_toml(Path(self.file), self.text)
        for key in settings.PERSONAL:
            self.assertNotIn(key, data)
        with self.assertRaisesRegex(VesperError, "the maintainer's alone"):
            settings.check_layer("defaults", {"windows": []}, personal_allowed=False)

    def test_what_a_project_may_set_is_marked_the_same_in_the_file_and_the_code(self):
        marked, table = [], ""
        for line in self.text.splitlines():
            if found := re.match(r"\[([a-z.-]+)\]", line):
                table = found[1]
            elif "[a project may set this]" in line:
                marked.append(f"{table}.{line.split('=')[0].strip()}")
        self.assertEqual(sorted(marked), sorted(settings.PROJECT_MAY_SET))
