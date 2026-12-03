import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from django.test import override_settings

from evennia.utils import logger
from evennia.utils.logger import mask_sensitive_input


class TestLogFileNoLoop(unittest.TestCase):
    """
    log_file must write synchronously when no event loop is running (early
    boot, synchronous test setUp). Deferring to a thread there either raises
    "no running event loop" or queues on a loop that never runs, silently
    dropping the line.
    """

    @patch("evennia.utils.logger._future_errback")
    @patch("evennia.utils.logger._open_log_file")
    @patch("evennia.utils.logger.clock")
    def test_no_loop_writes_synchronously(self, mock_clock, mock_open, mock_fe):
        mock_clock.loop_running.return_value = False
        handle = MagicMock()
        mock_open.return_value = handle
        logger.log_file("hello", filename="test.log")
        mock_clock.defer_to_thread.assert_not_called()
        handle.write.assert_called_once()
        handle.flush.assert_called_once()

    @patch("evennia.utils.logger._future_errback")
    @patch("evennia.utils.logger._open_log_file")
    @patch("evennia.utils.logger.clock")
    def test_running_loop_defers_to_thread(self, mock_clock, mock_open, mock_fe):
        mock_clock.loop_running.return_value = True
        handle = MagicMock()
        mock_open.return_value = handle
        logger.log_file("hello", filename="test.log")
        mock_clock.defer_to_thread.assert_called_once()
        handle.write.assert_not_called()


class TestMaskSensitiveInput(unittest.TestCase):
    def test_connect(self):
        self.assertEqual(
            mask_sensitive_input("connect johnny password123"), "connect johnny ***********"
        )
        self.assertEqual(
            mask_sensitive_input('connect "johnny five" "password 123"'),
            'connect "johnny five" **************',
        )
        self.assertEqual(mask_sensitive_input("conn johnny pass"), "conn johnny ********")

    def test_create(self):
        self.assertEqual(
            mask_sensitive_input("create johnny password123"), "create johnny ***********"
        )
        self.assertEqual(mask_sensitive_input("cr johnny pass"), "cr johnny ********")

    def test_password(self):
        self.assertEqual(
            mask_sensitive_input("@password oldpassword = newpassword"),
            "@password *************************",
        )
        self.assertEqual(
            mask_sensitive_input("password oldpassword newpassword"),
            "password ***********************",
        )

    def test_userpassword(self):
        self.assertEqual(
            mask_sensitive_input("@userpassword johnny = password234"),
            "@userpassword johnny = ***********",
        )

    def test_userpassword_abbreviated_with_symbols(self):
        masked = mask_sensitive_input("@userp johnny = hunter2!")
        self.assertNotIn("hunter2", masked)
        self.assertTrue(masked.startswith("@userp johnny = "))

    def test_password_abbreviated(self):
        self.assertNotIn("new!pw", mask_sensitive_input("@pass old = new!pw"))

    def test_shortest_verb_prefixes(self):
        self.assertNotIn("Hunter2!", mask_sensitive_input("@us bob = Hunter2!"))
        self.assertNotIn("Hunter2!", mask_sensitive_input("@user bob = Hunter2!"))
        self.assertNotIn("new!pw", mask_sensitive_input("@pas old = new!pw"))

    def test_a_switch_on_the_verb_is_masked_too(self):
        for line in (
            "@userpassword/x bob = Hunter2!",
            "@us/x bob = Hunter2!",
            "@password/x old = Hunter2!",
        ):
            with self.subTest(line=line):
                self.assertNotIn("Hunter2!", mask_sensitive_input(line))

    def test_words_spelled_from_create_letters_are_not_masked(self):
        for line in ("treat bob arm", "trace bob", "treat bob"):
            with self.subTest(line=line):
                self.assertEqual(mask_sensitive_input(line), line)

    def test_a_logged_in_line_skips_the_login_masks(self):
        self.assertEqual(
            mask_sensitive_input("create place The Hotel", logged_in=True),
            "create place The Hotel",
        )
        self.assertNotIn("Hotel", mask_sensitive_input("create place The Hotel"))
        self.assertNotIn(
            "Hunter2!", mask_sensitive_input("@password old = Hunter2!", logged_in=True)
        )

    def test_non_sensitive(self):
        safe = "say connect johnny password123"
        self.assertEqual(mask_sensitive_input(safe), safe)

    @override_settings(AUDIT_MASKS=[{"mylogin": r"^mylogin\s+\w+\s+(?P<secret>.+)$"}])
    def test_override_settings_masks(self):
        self.assertEqual(
            mask_sensitive_input("mylogin johnny customsecret"), "mylogin johnny ************"
        )
        # default masks are replaced when overridden.
        self.assertEqual(
            mask_sensitive_input("connect johnny password123"),
            "connect johnny password123",
        )


class TestPruneRotatedLogs(unittest.TestCase):
    """prune_rotated_logs deletes rotated backups only, per retention and count."""

    def setUp(self):
        import shutil
        import tempfile

        from evennia.utils import logger

        self.logger = logger
        self.tmpdir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmpdir, ignore_errors=True)
        self._old_logdir = logger._LOGDIR
        self._old_last_run = logger._LOG_PRUNE_LAST_RUN
        logger._LOGDIR = self.tmpdir
        logger._LOG_PRUNE_LAST_RUN = 0
        self.addCleanup(self._restore_globals)

    def _restore_globals(self):
        self.logger._LOGDIR = self._old_logdir
        self.logger._LOG_PRUNE_LAST_RUN = self._old_last_run

    def _make(self, name, age_days=0.0):
        import os
        import time

        path = os.path.join(self.tmpdir, name)
        with open(path, "w") as fil:
            fil.write("log line\n")
        mtime = time.time() - age_days * 86400
        os.utime(path, (mtime, mtime))
        return path

    def _names(self):
        import os

        return sorted(os.listdir(self.tmpdir))

    @override_settings(LOG_ROTATED_RETENTION_DAYS=14, LOG_ROTATED_MAX_BACKUPS=0)
    def test_retention_deletes_old_keeps_new_never_active(self):
        self._make("server.log", age_days=30)  # active log: never pruned
        self._make("server.log.2026_05_01__1", age_days=20)
        self._make("server.log.2026_06_10__1", age_days=1)
        self._make("game.log.2026_05_01__1", age_days=20)  # not in prune names

        deleted = self.logger.prune_rotated_logs(force=True)

        self.assertEqual(deleted, 1)
        self.assertEqual(
            self._names(),
            ["game.log.2026_05_01__1", "server.log", "server.log.2026_06_10__1"],
        )

    @override_settings(LOG_ROTATED_RETENTION_DAYS=0, LOG_ROTATED_MAX_BACKUPS=2)
    def test_max_backups_counted_per_base_name(self):
        for age in (1, 2, 3, 4):
            self._make(f"server.log.2026_06_0{age}__1", age_days=age)
        for age in (1, 2, 3):
            self._make(f"portal.log.2026_06_0{age}__1", age_days=age)

        deleted = self.logger.prune_rotated_logs(force=True)

        self.assertEqual(deleted, 3)  # 2 oldest server + 1 oldest portal
        self.assertEqual(
            self._names(),
            [
                "portal.log.2026_06_01__1",
                "portal.log.2026_06_02__1",
                "server.log.2026_06_01__1",
                "server.log.2026_06_02__1",
            ],
        )

    @override_settings(LOG_ROTATED_RETENTION_DAYS=0, LOG_ROTATED_MAX_BACKUPS=0)
    def test_both_zero_disables_pruning(self):
        self._make("server.log.2026_01_01__1", age_days=300)

        self.assertEqual(self.logger.prune_rotated_logs(force=True), 0)
        self.assertEqual(self._names(), ["server.log.2026_01_01__1"])

    @override_settings(
        LOG_ROTATED_RETENTION_DAYS=14,
        LOG_ROTATED_MAX_BACKUPS=0,
        LOG_ROTATED_PRUNE_MIN_INTERVAL=3600,
    )
    def test_min_interval_throttles_unforced_runs(self):
        self._make("server.log.2026_05_01__1", age_days=20)
        self.assertEqual(self.logger.prune_rotated_logs(force=True), 1)

        self._make("server.log.2026_05_02__1", age_days=20)
        # within the interval: unforced call is a no-op, forced call prunes
        self.assertEqual(self.logger.prune_rotated_logs(), 0)
        self.assertEqual(self._names(), ["server.log.2026_05_02__1"])
        self.assertEqual(self.logger.prune_rotated_logs(force=True), 1)
        self.assertEqual(self._names(), [])

    @override_settings(LOG_ROTATED_RETENTION_DAYS=14, LOG_ROTATED_MAX_BACKUPS=0)
    def test_file_vanishing_mid_scan_is_skipped(self):
        import os
        from unittest import mock

        self._make("server.log.2026_05_01__1", age_days=20)
        gone = self._make("server.log.2026_05_02__1", age_days=20)

        real_getmtime = os.path.getmtime

        def racy_getmtime(path):
            # simulate the portal process deleting the file between
            # listdir and the stat (both processes prune at startup)
            if path == gone:
                raise OSError("vanished")
            return real_getmtime(path)

        with mock.patch.object(self.logger.os.path, "getmtime", racy_getmtime):
            deleted = self.logger.prune_rotated_logs(force=True)

        self.assertEqual(deleted, 1)
        self.assertIn("server.log.2026_05_02__1", self._names())


class TestWeeklyLogFileRecovery(unittest.TestCase):
    """A failed rotation or a closed handle never stops the log file taking writes."""

    def setUp(self):
        import shutil
        import tempfile

        self.tmpdir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmpdir, ignore_errors=True)
        prune = patch.object(logger, "prune_rotated_logs")
        prune.start()
        self.addCleanup(prune.stop)
        self.logfile = logger.WeeklyLogFile("server.log", self.tmpdir, max_size=10)
        self.addCleanup(self.logfile.close)

    def _read(self, name="server.log"):
        import os

        with open(os.path.join(self.tmpdir, name)) as fil:
            return fil.read()

    def test_failed_rename_reopens_and_backs_off(self):
        from twisted.python import logfile

        self.logfile.write("0123456789\n")
        # the traceback goes through write again, as the server log observer does
        with (
            patch.object(logfile.os, "rename", side_effect=OSError("busy")) as rename,
            patch.object(logger, "log_trace", side_effect=self.logfile.write) as trace,
        ):
            self.logfile.write("after\n")
            self.logfile.write("again\n")

        self.assertEqual(rename.call_count, 1)
        trace.assert_called_once()
        self.assertEqual(
            self._read(), "0123456789\nCould not rotate the log file server.log.after\nagain\n"
        )

        self.logfile.retry_rotate_at = 0
        self.logfile.write("rotated\n")
        self.assertEqual(self._read(), "rotated\n")

    def test_capped_file_drops_lines_until_rotation_succeeds(self):
        from twisted.python import logfile

        big = "x" * self.logfile.size_cap + "\n"
        self.logfile.write(big)
        with (
            patch.object(logfile.os, "rename", side_effect=OSError("busy")),
            patch.object(logger, "log_trace", side_effect=self.logfile.write),
        ):
            # the failed rotate's traceback is the first dropped line
            self.logfile.write("a\n")
            self.logfile.write("b\n")
            self.assertEqual(self.logfile.dropped_lines, 2)

            self.logfile.capped_retry_at = 0
            self.logfile.write("c\n")

        stuck = self._read()
        self.assertTrue(stuck.startswith(big))
        notes = stuck[len(big) :].splitlines()
        self.assertEqual(len(notes), 2)
        self.assertRegex(notes[0], r"could not rotate; dropped 1 lines since the last note\.$")
        self.assertRegex(notes[1], r"could not rotate; dropped 3 lines since the last note\.$")

        self.logfile.capped_retry_at = 0
        self.logfile.write("d\n")

        fresh = self._read().splitlines()
        self.assertRegex(fresh[0], r"rotated after reaching its size cap; dropped 1 lines")
        self.assertEqual(fresh[1:], ["d"])

    def test_closed_handle_reopens_on_write(self):
        self.logfile.write("one\n")
        self.logfile._file.close()

        self.logfile.write("two\n")

        self.assertEqual(self._read(), "one\ntwo\n")


class _GatedFile:
    """A log file whose writes wait at a gate the test opens."""

    name = "gated.log"

    def __init__(self):
        self.gate = threading.Event()
        self.entered = threading.Event()
        self.written = []

    def write(self, data):
        self.entered.set()
        self.gate.wait(5)
        self.written.append(data)

    def flush(self):
        pass


def _wait_for(check, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not check():
        if time.monotonic() > deadline:
            raise AssertionError("timed out waiting for the log writer")
        time.sleep(0.001)


class TestQueuedLogFile(unittest.TestCase):
    """The process log is written on a thread of its own: logging never waits on the disk."""

    def test_writes_return_while_the_disk_is_stuck(self):
        gated = _GatedFile()
        front = logger.QueuedLogFile(gated)
        started = time.monotonic()
        for n in range(100):
            front.write(f"line {n}\n")
        self.assertLess(time.monotonic() - started, 1.0)
        gated.gate.set()
        front.close()
        self.assertEqual("".join(gated.written), "".join(f"line {n}\n" for n in range(100)))

    def test_lines_are_written_in_batches(self):
        gated = _GatedFile()
        front = logger.QueuedLogFile(gated)
        front.write("first\n")
        gated.entered.wait(5)
        for n in range(10):
            front.write(f"{n}\n")
        gated.gate.set()
        front.close()
        self.assertEqual(gated.written, ["first\n", "".join(f"{n}\n" for n in range(10))])

    def test_a_full_queue_drops_lines_and_says_how_many(self):
        gated = _GatedFile()
        front = logger.QueuedLogFile(gated, maxlines=3)
        front.write("first\n")
        gated.entered.wait(5)
        for n in range(5):
            front.write(f"x{n}\n")
        gated.gate.set()
        front.close()
        text = "".join(gated.written)
        self.assertIn("first\nx0\nx1\nx2\n", text)
        self.assertNotIn("x3", text)
        self.assertRegex(text, r"\[!!\] The log writer fell behind and dropped 2 line\(s\)\.\n$")

    def test_a_failed_write_does_not_stop_the_writer(self):
        import io

        written, calls = [], []

        class Broken:
            name = "broken.log"

            def write(self, data):
                calls.append(data)
                if len(calls) == 1:
                    raise OSError("disk full")
                written.append(data)

            def flush(self):
                pass

        with patch("sys.stderr", new_callable=io.StringIO) as stderr:
            front = logger.QueuedLogFile(Broken())
            front.write("lost\n")
            _wait_for(lambda: calls)
            front.write("kept\n")
            front.close()
        self.assertEqual(written, ["kept\n"])
        self.assertIn("OSError: disk full", stderr.getvalue())

    def test_close_gives_up_on_a_stuck_writer(self):
        gated = _GatedFile()
        front = logger.QueuedLogFile(gated)
        front.write("stuck\n")
        gated.entered.wait(5)
        started = time.monotonic()
        front.close(timeout=0.2)
        self.assertLess(time.monotonic() - started, 2.0)
        gated.gate.set()

    def test_it_writes_through_to_a_real_log_file(self):
        import os
        import shutil
        import tempfile

        tmpdir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmpdir, ignore_errors=True)
        logfile = logger.WeeklyLogFile("server.log", tmpdir)
        self.addCleanup(logfile.close)
        observer = logger.GetServerLogObserver()(logger.QueuedLogFile(logfile))
        observer({"log_format": "hello {who}", "who": "there", "log_time": 0})
        observer.observer._outFile.close()
        with open(os.path.join(tmpdir, "server.log")) as fil:
            self.assertRegex(fil.read(), r"hello there\n$")


class TestThrottledLogObserver(unittest.TestCase):
    """A failing observer reports to stderr once per interval and never raises."""

    def setUp(self):
        import io

        self.events = []
        self.failing = True
        self.observer = logger.ThrottledLogObserver(self._observe)
        stderr = patch("sys.stderr", new_callable=io.StringIO)
        self.stderr = stderr.start()
        self.addCleanup(stderr.stop)

    def _observe(self, event):
        if self.failing:
            raise ValueError("I/O operation on closed file.")
        self.events.append(event)

    def test_repeated_failures_report_once_per_interval(self):
        for _ in range(3):
            self.observer({"n": 1})

        report = self.stderr.getvalue()
        self.assertEqual(report.count("ValueError: I/O operation on closed file."), 1)
        self.assertIn("dropped 1 event(s)", report)

        self.observer.report_at = 0
        self.observer({"n": 2})
        self.assertIn("dropped 3 event(s)", self.stderr.getvalue())

    def test_working_observer_gets_every_event(self):
        self.failing = False

        self.observer({"n": 1})
        self.observer({"n": 2})

        self.assertEqual(self.events, [{"n": 1}, {"n": 2}])
        self.assertEqual(self.stderr.getvalue(), "")

    def test_server_log_observer_is_throttled(self):
        observer = logger.GetServerLogObserver()(MagicMock())

        self.assertIsInstance(observer, logger.ThrottledLogObserver)


class TestRepeatLimit(unittest.TestCase):
    """A failure logged again and again is written once per window, then counted."""

    def setUp(self):
        from twisted import logger as twisted_logger

        self.now = 1000.0
        self.lines = []
        recorder = MagicMock(spec=twisted_logger.Logger)
        recorder.error.side_effect = lambda fmt, **kw: self.lines.append(kw.get("line", fmt))
        for target, value in (
            ("log", recorder),
            ("_repeats", logger._RepeatLimit(window=60, clock=lambda: self.now)),
        ):
            patcher = patch.object(logger, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _fail(self, number):
        try:
            raise ConnectionError(f"unable to open database file (attempt {number})")
        except ConnectionError:
            logger.log_trace("System scheduler: error firing 'npc_ai'")

    def test_ten_thousand_identical_failures_write_a_handful_of_lines(self):
        for number in range(10_000):
            self._fail(number)
        written = len(self.lines)
        self.assertLess(written, 15)
        self.assertEqual(sum("Traceback" in line for line in self.lines), 1)

        self.now += 61
        self._fail(10_000)

        summary = self.lines[written]
        self.assertIn("9999", summary)
        self.assertIn("ConnectionError", summary)
        self.assertIn("npc_ai", summary)
        self.assertEqual(sum("Traceback" in line for line in self.lines), 2)

    def test_a_quiet_failure_gets_its_count_from_the_next_logged_line(self):
        for number in range(3):
            self._fail(number)
        self.now += 61

        logger.log_err("something else")

        self.assertTrue(any("2 more time" in line for line in self.lines), self.lines)

    def test_different_messages_from_one_place_are_each_written(self):
        for name in ("a", "b", "a"):
            logger.log_err(f"could not load {name}")

        self.assertEqual(self.lines, ["could not load a", "could not load b"])

    def test_one_message_from_two_places_is_written_twice(self):
        logger.log_err("same text")
        logger.log_err("same text")

        self.assertEqual(self.lines, ["same text", "same text"])
