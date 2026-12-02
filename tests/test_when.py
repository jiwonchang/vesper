import unittest
from datetime import datetime, time, timedelta, timezone

from vesper import when


class Lengths(unittest.TestCase):
    def test_reads_each_unit(self):
        self.assertEqual(when.length("90s"), timedelta(seconds=90))
        self.assertEqual(when.length("5m"), timedelta(minutes=5))
        self.assertEqual(when.length("24h"), timedelta(days=1))
        self.assertEqual(when.length("2d"), timedelta(days=2))

    def test_refuses_anything_else(self):
        for text in ("5", "m", "5 minutes", "-5m", "1.5h", ""):
            with self.assertRaises(ValueError, msg=text):
                when.length(text)

    def test_says_a_length_back(self):
        self.assertEqual(when.say_length(timedelta(seconds=90)), "1m 30s")
        self.assertEqual(when.say_length(timedelta(minutes=20)), "20m")
        self.assertEqual(when.say_length(timedelta(hours=3)), "3h")
        self.assertEqual(when.say_length(timedelta(hours=24)), "1d")
        self.assertEqual(when.say_length(timedelta(seconds=1930)), "32m 10s")
        self.assertEqual(when.say_length(timedelta(hours=1, minutes=30)), "1h 30m")
        self.assertEqual(when.say_length(timedelta(0)), "0s")


class Clocks(unittest.TestCase):
    def test_reads_a_time_of_day(self):
        self.assertEqual(when.clock("02:00"), time(2, 0))
        self.assertEqual(when.clock("9:30"), time(9, 30))

    def test_refuses_anything_else(self):
        for text in ("24:00", "12:60", "noon", "0200"):
            with self.assertRaises(ValueError, msg=text):
                when.clock(text)


class Moments(unittest.TestCase):
    def test_a_time_from_the_host_keeps_its_zone(self):
        self.assertEqual(when.from_host("2030-03-06T03:00:00Z"), datetime(2030, 3, 6, 3, 0, tzinfo=timezone.utc))

    def test_a_run_is_named_for_its_start_in_utc(self):
        moment = datetime(2030, 3, 6, 4, 0, 5, tzinfo=timezone(timedelta(hours=1)))
        self.assertEqual(when.run_id(moment), "20300306T030005Z")
        self.assertEqual(when.stamp(moment), "2030-03-06 03:00 UTC")
