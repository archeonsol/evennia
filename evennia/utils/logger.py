"""
Logging facilities

These are thin wrappers on top of Twisted's logging facilities; logs
are all directed either to stdout (if Evennia is running in
interactive mode) or to $GAME_DIR/server/logs.

The log_file() function uses its own threading system to log to
arbitrary files in $GAME_DIR/server/logs.

Note: All logging functions have two aliases, log_type() and
log_typemsg(). This is for historical, back-compatible reasons.

"""

import atexit
import os
import queue
import re
import sys
import threading
import time
from datetime import datetime
from traceback import format_exc, format_exception_only, walk_tb

from django.conf import settings
from twisted import logger as twisted_logger
from twisted.python import logfile
from twisted.python import util as twisted_util

from evennia.utils import clock

log = twisted_logger.Logger()


def _future_errback(future, errback):
    """Attach a Twisted-style errback to an asyncio Future from defer_to_thread."""

    def _done(fut):
        exc = fut.exception()
        if exc is not None:
            from twisted.python.failure import Failure

            clock.run_callback(errback, Failure(exc), _task_kind="generic")

    future.add_done_callback(_done)
    return future


_LOGDIR = None
_LOG_ROTATE_SIZE = None
_TIMEZONE = None
_CHANNEL_LOG_NUM_TAIL_LINES = None

_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


_SENSITIVE_INPUT_PATTERNS = None
_SENSITIVE_INPUT_PATTERNS_SIGNATURE = None
#: AUDIT_MASKS labels for verbs that exist only before login.
_LOGIN_MASK_LABELS = frozenset({"connect", "create"})


def _compile_sensitive_input_patterns():
    """
    Compile masking regexes from settings.AUDIT_MASKS, as ``(label, pattern)`` pairs.
    """
    patterns = []
    masks = getattr(settings, "AUDIT_MASKS", [])
    signature = repr(masks)

    for mask in masks:
        # auditing format is list[dict[label -> regex]], but we also
        # support plain regex strings as a convenience.
        if isinstance(mask, dict):
            regexes = mask.items()
        else:
            regexes = [("", mask)]
        for label, regex in regexes:
            try:
                patterns.append((label, re.compile(regex, re.IGNORECASE)))
            except re.error as err:
                log_err(f"Invalid AUDIT_MASKS regex '{regex}': {err}")

    return patterns, signature


def mask_sensitive_input(msg, *, logged_in=False):
    """
    Mask sensitive command arguments in a raw command string.

    Args:
        msg (str): Raw command line.
        logged_in (bool): The line came from a logged-in session, where the
            ``connect`` and ``create`` masks are skipped: those verbs log in, so
            the same words in game are an ordinary verb such as ``create place``.

    Returns:
        str: Same string, with sensitive segments replaced by ``*``.
    """
    global _SENSITIVE_INPUT_PATTERNS, _SENSITIVE_INPUT_PATTERNS_SIGNATURE
    if not msg:
        return msg

    if _SENSITIVE_INPUT_PATTERNS is None:
        _SENSITIVE_INPUT_PATTERNS, _SENSITIVE_INPUT_PATTERNS_SIGNATURE = (
            _compile_sensitive_input_patterns()
        )
    else:
        current_signature = repr(getattr(settings, "AUDIT_MASKS", []))
        if current_signature != _SENSITIVE_INPUT_PATTERNS_SIGNATURE:
            _SENSITIVE_INPUT_PATTERNS, _SENSITIVE_INPUT_PATTERNS_SIGNATURE = (
                _compile_sensitive_input_patterns()
            )

    for label, pattern in _SENSITIVE_INPUT_PATTERNS:
        if logged_in and label in _LOGIN_MASK_LABELS:
            continue
        match = pattern.match(msg)
        if match:
            if "secret" not in pattern.groupindex:
                continue
            start, end = match.span("secret")
            # Keep rough size information while still obscuring short secrets.
            masked = "*" * max(8, end - start)
            return f"{msg[:start]}{masked}{msg[end:]}"
    return msg


def _log(msg, logfunc, prefix="", **kwargs):
    try:
        msg = str(msg)
    except Exception as err:
        msg = str(err)
    if kwargs:
        logfunc(msg, **kwargs)
    else:
        try:
            for line in msg.splitlines():
                logfunc("{line}", prefix=prefix, line=line)
        except Exception as err:
            log.error("Log failure: {err}", err=err)


def _text(msg):
    try:
        return str(msg)
    except Exception as err:
        return str(err)


def _kwargs_key(kwargs):
    return tuple(sorted((name, repr(value)) for name, value in kwargs.items()))


# A failure that repeats every tick writes its traceback once per window, not once per tick.
_REPEAT_WINDOW_SECONDS = 60
# Ended windows are looked for at most this often, so the check costs nothing per line.
_REPEAT_SWEEP_SECONDS = 1


class _Window:
    __slots__ = ("ends", "repeats", "label", "prefix")

    def __init__(self, ends, label, prefix):
        self.ends = ends
        self.repeats = 0
        self.label = label
        self.prefix = prefix


class _RepeatLimit:
    """
    Writes the first of a run of identical failures and counts the rest.

    A failure is identical when it has the same message from the same place:
    for `log_err` the calling line, for `log_trace` the frames of the traceback.
    The first one in a window is written in full. Repeats inside the window are
    counted. The count is written as one line by the first logged line after the
    window ends, whatever that line is.

    """

    def __init__(self, window=_REPEAT_WINDOW_SECONDS, clock=time.monotonic):
        self.window = window
        self.clock = clock
        self.lock = threading.Lock()
        self.windows = {}
        self.next_sweep = 0.0

    def admit(self, key, *, label, prefix):
        """
        Args:
            key (tuple): Identifies the failure.
            label (str): One line naming the failure in the repeat count.
            prefix (str): Log prefix of the repeat count line.

        Returns:
            bool: True when this occurrence should be written.

        """
        now = self.clock()
        with self.lock:
            ended = self._sweep(now) if now >= self.next_sweep else []
            window = self.windows.get(key)
            if window is not None and now < window.ends:
                window.repeats += 1
                admitted = False
            else:
                if window is not None and window.repeats:
                    ended.append(window)
                self.windows[key] = _Window(now + self.window, label, prefix)
                admitted = True
        for window in ended:
            _log(
                f"{window.label} (repeated {window.repeats} more time(s) "
                f"in the {self.window}s after it was logged)",
                log.error,
                prefix=window.prefix,
            )
        return admitted

    def _sweep(self, now):
        self.next_sweep = now + _REPEAT_SWEEP_SECONDS
        ended = [key for key, window in self.windows.items() if now >= window.ends]
        return [w for w in (self.windows.pop(key) for key in ended) if w.repeats]


_repeats = _RepeatLimit()


# log call functions (each has legacy aliases)


def log_info(msg, **kwargs):
    """
    Logs any generic debugging/informative info that should appear in the log.

    Args:
        msg: (string) The message to be logged.
        **kwargs: If given, The `msg` is parsed as a format string with `{..}`
            formatting markers that should match the keywords.

    """
    _log(msg, log.info, **kwargs)


info = log_info
log_infomsg = log_info
log_msg = log_info


def log_warn(msg, **kwargs):
    """
    Logs warnings that aren't critical but should be noted.

    Args:
        msg (str): The message to be logged.
        **kwargs: If given, The `msg` is parsed as a format string with `{..}`
            formatting markers that should match the keywords.

    """
    _log(msg, log.warn, **kwargs)


warn = log_warn
warning = log_warn
log_warnmsg = log_warn


def log_err(msg, **kwargs):
    """
    Logs an error message to the server log.

    Args:
        msg (str): The message to be logged.
        **kwargs: If given, The `msg` is parsed as a format string with `{..}`
            formatting markers that should match the keywords.

    """
    caller = sys._getframe(1)
    key = (
        "err",
        caller.f_code.co_filename,
        caller.f_lineno,
        _text(msg),
        _kwargs_key(kwargs),
    )
    if _repeats.admit(key, label=_text(msg).partition("\n")[0], prefix=""):
        _log(msg, log.error, **kwargs)


error = log_err
err = log_err
log_errmsg = log_err


def log_trace(msg=None, **kwargs):
    """
    Log a traceback to the log. This should be called from within an
    exception.

    Args:
        msg (str, optional): Adds an extra line with added info
            at the end of the traceback in the log.
        **kwargs: If given, The `msg` is parsed as a format string with `{..}`
            formatting markers that should match the keywords.

    """
    exc_type, exc, tb = sys.exc_info()
    frames = tuple((frame.f_code.co_filename, lineno) for frame, lineno in walk_tb(tb))
    key = ("trace", exc_type, frames, _text(msg), _kwargs_key(kwargs))
    label = "".join(format_exception_only(exc_type, exc)).strip()
    if frames:
        label = f"{label} at {frames[-1][0]}:{frames[-1][1]}"
    if msg:
        first_line = _text(msg).partition("\n")[0]
        label = f"{first_line}: {label}"
    if not _repeats.admit(key, label=label, prefix="!!"):
        return
    tracestring = format_exc()
    if tracestring:
        _log(tracestring, log.error, prefix="!!", **kwargs)
        if msg:
            _log(msg, log.error, prefix="!!", **kwargs)


log_tracemsg = log_trace
exception = log_trace
critical = log_trace
trace = log_trace


def log_dep(msg, **kwargs):
    """
    Prints a deprecation message.

    Args:
        msg (str): The deprecation message to log.
        **kwargs: If given, The `msg` is parsed as a format string with `{..}`
            formatting markers that should match the keywords.

    """
    _log(msg, log.warn, prefix="DP", **kwargs)


dep = log_dep
deprecated = log_dep
log_depmsg = log_dep


def log_sec(msg, **kwargs):
    """
    Prints a security-related message.

    Args:
        msg (str): The security message to log.
        **kwargs: If given, The `msg` is parsed as a format string with `{..}`
            formatting markers that should match the keywords.

    """
    _log(msg, log.info, prefix="SS", **kwargs)


sec = log_sec
security = log_sec
log_secmsg = log_sec


def log_server(msg, **kwargs):
    """
    This is for the Portal to log captured Server stdout messages (it's
    usually only used during startup, before Server log is open)

    Args:
        msg (str): The message to be logged.
        **kwargs: If given, The `msg` is parsed as a format string with `{..}`
            formatting markers that should match the keywords.
    """
    _log(msg, log.info, prefix="Server", **kwargs)


class GetLogObserver:
    """
    Sets up how the system logs are formatted.

    """

    component_prefix = ""
    event_levels = {
        twisted_logger.LogLevel.debug: "??",
        twisted_logger.LogLevel.info: "..",
        twisted_logger.LogLevel.warn: "WW",
        twisted_logger.LogLevel.error: "EE",
        twisted_logger.LogLevel.critical: "!!",
    }

    def format_log_event(self, event):
        """
        By assigning log_system here, we skip the spammy display of namespace/level
        in the default log output.

        [component_prefix] [date] [system/lvl] [msg]

        """
        # setting log_system fills the [..] block after the time stamp
        prefix = event.get("prefix", "")
        if prefix:
            event["log_system"] = prefix
        else:
            lvl = event.get("log_level", twisted_logger.LogLevel.info)
            event["log_system"] = self.event_levels.get(lvl, "-")
        event["log_format"] = str(event.get("log_format", ""))
        component_prefix = self.component_prefix or ""
        log_msg = twisted_logger.formatEventAsClassicLogText(
            event, formatTime=lambda e: twisted_logger.formatTime(e, _TIME_FORMAT)
        )
        if log_msg is None:
            return None
        return f"{component_prefix}{log_msg}"

    def __call__(self, outfile):
        return ThrottledLogObserver(twisted_logger.FileLogObserver(outfile, self.format_log_event))


# Twisted prints a full traceback to stderr for every event a broken observer drops,
# and the Server's stderr is a file nothing rotates.
_OBSERVER_FAILURE_REPORT_SECONDS = 60


class ThrottledLogObserver:
    """
    Wraps a log observer so that, while it keeps failing, its traceback reaches
    stderr at most once per `_OBSERVER_FAILURE_REPORT_SECONDS`, with a count of
    the events it dropped since the last report.

    """

    def __init__(self, observer):
        self.observer = observer
        self.dropped = 0
        self.report_at = 0.0

    def __call__(self, event):
        try:
            self.observer(event)
        except Exception:
            self.dropped += 1
            now = time.time()
            if now < self.report_at:
                return
            self.report_at = now + _OBSERVER_FAILURE_REPORT_SECONDS
            sys.stderr.write(
                f"Log observer {self.observer!r} dropped {self.dropped} event(s); "
                f"next report in {_OBSERVER_FAILURE_REPORT_SECONDS}s at most:\n{format_exc()}"
            )
            sys.stderr.flush()
            self.dropped = 0


# Called by server/portal on startup


class GetPortalLogObserver(GetLogObserver):
    component_prefix = "|Portal| "


class GetServerLogObserver(GetLogObserver):
    component_prefix = ""


# logging overrides


def timeformat(when=None):
    """
    This helper function will format the current time in the same
    way as the twisted logger does, including time zone info. Only
    difference from official logger is that we only use two digits
    for the year and don't show timezone for GMT times.

    Args:
        when (int, optional): This is a time in POSIX seconds on the form
            given by time.time(). If not given, this function will
            use the current time.

    Returns:
        timestring (str): A formatted string of the given time.

    """
    when = when if when else time.time()

    # time zone offset: UTC - the actual offset
    tz_offset = datetime.utcfromtimestamp(when) - datetime.fromtimestamp(when)
    tz_offset = tz_offset.days * 86400 + tz_offset.seconds
    # correct given time to utc
    when = datetime.utcfromtimestamp(when - tz_offset)

    if tz_offset == 0:
        tz = ""
    else:
        tz_hour = abs(int(tz_offset // 3600))
        tz_mins = abs(int(tz_offset // 60 % 60))
        tz_sign = "-" if tz_offset >= 0 else "+"
        tz = "%s%02d%s" % (tz_sign, tz_hour, (":%02d" % tz_mins if tz_mins else ""))

    return "%d-%02d-%02d %02d:%02d:%02d%s" % (
        when.year - 2000,
        when.month,
        when.day,
        when.hour,
        when.minute,
        when.second,
        tz,
    )


# a rotate that keeps failing retries once per interval, not on every write
_LOG_ROTATE_RETRY_SECONDS = 60
# A file this many times its max_size can only be one whose rotation keeps failing.
# Past it, lines are dropped and counted, so an error loop cannot fill the disk.
_LOG_SIZE_CAP_FACTOR = 100


class WeeklyLogFile(logfile.DailyLogFile):
    """
    Log file that rotates once per week by default. Overrides key methods to change format.

    """

    def __init__(self, name, directory, defaultMode=None, day_rotation=7, max_size=1000000):
        """
        Args:
            name (str): Name of log file.
            directory (str): Directory holding the file.
            defaultMode (str): Permissions used to create file. Defaults to
                current permissions of this file if it exists.
            day_rotation (int): How often to rotate the file.
            max_size (int): Max size of log file before rotation (regardless of
                time). Defaults to 1M.

        """
        # reentrant: a failed rotate logs its traceback through write
        self._lock = threading.RLock()
        self.day_rotation = day_rotation
        self.max_size = max_size
        self.size = 0
        self.retry_rotate_at = 0.0
        self.size_cap = max_size * _LOG_SIZE_CAP_FACTOR
        self.dropped_lines = 0
        self.capped_retry_at = 0.0
        logfile.DailyLogFile.__init__(self, name, directory, defaultMode=defaultMode)

    def _openFile(self):
        logfile.DailyLogFile._openFile(self)
        self.size = self._file.tell()

    def shouldRotate(self):
        """Rotate when the date has changed since last write"""
        # all dates here are tuples (year, month, day)
        if time.time() < self.retry_rotate_at:
            return False
        now = self.toDate()
        then = self.lastDate
        return (
            now[0] > then[0]
            or now[1] > then[1]
            or now[2] > (then[2] + self.day_rotation)
            or self.size >= self.max_size
        )

    def suffix(self, tupledate):
        """Return the suffix given a (year, month, day) tuple or unixtime.
        Format changed to have 03 for march instead of 3 etc (retaining unix
        file order)

        If we get duplicate suffixes in location (due to hitting size limit),
        we append __1, __2 etc.

        Examples:
            server.log.2020_01_29
            server.log.2020_01_29__1
            server.log.2020_01_29__2

        """
        suffix = ""
        copy_suffix = 0
        while True:
            try:
                suffix = "_".join(["{:02d}".format(part) for part in tupledate])
            except Exception:
                # try taking a float unixtime
                suffix = "_".join(["{:02d}".format(part) for part in self.toDate(tupledate)])

            suffix += f"__{copy_suffix}" if copy_suffix else ""

            if os.path.exists(f"{self.path}.{suffix}"):
                # Append a higher copy_suffix to try to break the tie (starting from 2)
                copy_suffix += 1
            else:
                break
        return suffix

    def rotate(self):
        with self._lock:
            try:
                super().rotate()
                prune_rotated_logs()
            except Exception:
                # Twisted closes the file before the rename, so a failed rename leaves it closed
                if self._file.closed:
                    self._openFile()
                self.retry_rotate_at = time.time() + _LOG_ROTATE_RETRY_SECONDS
                log_trace(f"Could not rotate the log file {self.name}.")

    def write(self, data):
        """
        Write data to log file

        """
        with self._lock:
            if self._file.closed:
                self._openFile()
            if self.size >= self.size_cap and not self._rotate_capped():
                self.dropped_lines += data.count("\n") or 1
                return
            logfile.BaseLogFile.write(self, data)
            self.lastDate = max(self.lastDate, self.toDate())
            self.size += len(data)

    def _rotate_capped(self):
        """
        On a file at its size cap, retry the rotation once per
        `_LOG_ROTATE_RETRY_SECONDS` and write a line with the count of lines dropped
        since the last one.

        Returns:
            bool: Whether the file rotated and takes lines again.

        """
        now = time.time()
        if now < self.capped_retry_at:
            return False
        # set first: a failed rotate logs its traceback through write, which drops it
        self.capped_retry_at = now + _LOG_ROTATE_RETRY_SECONDS
        self.flush()
        self.rotate()
        rotated = self.size < self.size_cap
        state = (
            "rotated after reaching its size cap"
            if rotated
            else "is over its size cap and could not rotate"
        )
        note = (
            f"{datetime.now().strftime(_TIME_FORMAT)} [!!] Log file {self.name} {state}; "
            f"dropped {self.dropped_lines} lines since the last note.\n"
        )
        self.dropped_lines = 0
        # straight to the file: BaseLogFile.write would try the rotation again
        self._file.write(note.encode("utf8"))
        self.flush()
        self.size += len(note)
        return rotated


# The Portal's and Server's own log lines reach the disk through one writer thread
# per file, so a slow disk, a rotation, or a burst of lines (a stall report's stack
# dump) never holds up the thread that logged them, which is usually the loop. The
# caller only formats the line and queues it.
#: Lines that may wait for the writer. Past this a line is dropped and counted.
_LOG_QUEUE_LINES = 20000
#: Lines the writer takes in one go, written together and flushed once.
_LOG_WRITE_BATCH = 500
#: How long an exiting process waits for the lines still queued.
_LOG_DRAIN_SECONDS = 5.0
_LOG_WRITER_STOP = object()


class QueuedLogFile:
    """
    The front of a log file that writes on a thread of its own.

    `write` queues the text and returns at once, and `flush` does nothing: the
    writer thread writes what is queued in batches and flushes after each one. A
    full queue drops the line and counts it, and the writer writes the count as a
    line of its own when it next writes. `close`, which also runs when the process
    exits, writes what is still queued, waiting at most `_LOG_DRAIN_SECONDS`.

    Args:
        logfile (twisted.python.logfile.BaseLogFile): The file the writer writes to.
        maxlines (int, optional): Lines that may wait in the queue.

    """

    def __init__(self, logfile, maxlines=_LOG_QUEUE_LINES):
        self.logfile = logfile
        self.queue = queue.Queue(maxsize=maxlines)
        self.dropped = 0
        self._count_lock = threading.Lock()
        self._report_at = 0.0
        self._closed = False
        self.thread = threading.Thread(
            target=self._run,
            name=f"LogWriter {getattr(logfile, 'name', 'log')}",
            daemon=True,
        )
        self.thread.start()
        atexit.register(self.close)

    def write(self, data):
        """
        Queue text for the writer. Never blocks.

        Args:
            data (str): Formatted log text.

        """
        try:
            self.queue.put_nowait(data)
        except queue.Full:
            with self._count_lock:
                self.dropped += 1

    def flush(self):
        """Do nothing: the writer flushes after every batch it writes."""

    def close(self, timeout=_LOG_DRAIN_SECONDS):
        """
        Write what is queued, then stop the writer.

        Args:
            timeout (float, optional): Seconds to wait for the writer at most.

        """
        if self._closed:
            return
        self._closed = True
        atexit.unregister(self.close)
        try:
            self.queue.put(_LOG_WRITER_STOP, timeout=timeout)
        except queue.Full:
            # The writer is stuck: the lines still queued are lost with it.
            return
        self.thread.join(timeout)

    def _run(self):
        """Write queued text until told to stop."""
        while True:
            batch = [self.queue.get()]
            while len(batch) < _LOG_WRITE_BATCH:
                try:
                    batch.append(self.queue.get_nowait())
                except queue.Empty:
                    break
            stop = any(item is _LOG_WRITER_STOP for item in batch)
            lines = [item for item in batch if item is not _LOG_WRITER_STOP]
            with self._count_lock:
                dropped, self.dropped = self.dropped, 0
            if dropped:
                lines.append(
                    f"{datetime.now().strftime(_TIME_FORMAT)} [!!] The log writer fell behind "
                    f"and dropped {dropped} line(s).\n"
                )
            if lines:
                self._write("".join(lines))
            if stop:
                return

    def _write(self, text):
        """Write and flush, outliving a failure: a dead writer would lose every later line."""
        try:
            self.logfile.write(text)
            self.logfile.flush()
        except Exception:
            now = time.time()
            if now < self._report_at:
                return
            self._report_at = now + _OBSERVER_FAILURE_REPORT_SECONDS
            sys.stderr.write(f"Log writer for {self.logfile!r} could not write:\n{format_exc()}")
            sys.stderr.flush()


# Arbitrary file logger


class EvenniaLogFile(logfile.LogFile):
    """
    A rotating logfile based off Twisted's LogFile. It overrides
    the LogFile's rotate method in order to append some of the last
    lines of the previous log to the start of the new log, in order
    to preserve a continuous chat history for channel log files.

    """

    # we delay import of settings to keep logger module as free
    # from django as possible.
    global _CHANNEL_LOG_NUM_TAIL_LINES
    if _CHANNEL_LOG_NUM_TAIL_LINES is None:
        from django.conf import settings

        _CHANNEL_LOG_NUM_TAIL_LINES = settings.CHANNEL_LOG_NUM_TAIL_LINES
    num_lines_to_append = max(1, _CHANNEL_LOG_NUM_TAIL_LINES)

    def rotate(self, num_lines_to_append=None):
        """
        Rotates our log file and appends some number of lines from
        the previous log to the start of the new one.

        """
        append_tail = (
            num_lines_to_append if num_lines_to_append is not None else self.num_lines_to_append
        )
        if not append_tail:
            logfile.LogFile.rotate(self)
            return
        lines = tail_log_file(self.path, 0, self.num_lines_to_append)
        super().rotate()
        for line in lines:
            self.write(line)

    def seek(self, *args, **kwargs):
        """
        Convenience method for accessing our _file attribute's seek method,
        which is used in tail_log_function.

        Args:
            *args: Same args as file.seek
            **kwargs: Same kwargs as file.seek

        """
        return self._file.seek(*args, **kwargs)

    def readlines(self, *args, **kwargs):
        """
        Convenience method for accessing our _file attribute's readlines method,
        which is used in tail_log_function.

        Args:
            *args: same args as file.readlines
            **kwargs: same kwargs as file.readlines

        Returns:
            lines (list): lines from our _file attribute.

        """
        lines = []
        for line in self._file.readlines(*args, **kwargs):
            try:
                lines.append(line.decode("utf-8"))
            except UnicodeDecodeError:
                try:
                    lines.append(str(line))
                except Exception:
                    lines.append("")
        return lines


_LOG_FILE_HANDLES = {}  # holds open log handles
_LOG_FILE_HANDLE_COUNTS = {}
_LOG_FILE_HANDLE_RESET = 500


def _open_log_file(filename):
    """
    Helper to open the log file (always in the log dir) and cache its
    handle.  Will create a new file in the log dir if one didn't
    exist.

    To avoid keeping the filehandle open indefinitely we reset it every
    _LOG_FILE_HANDLE_RESET accesses. This may help resolve issues for very
    long uptimes and heavy log use.

    """
    # we delay import of settings to keep logger module as free
    # from django as possible.
    global _LOG_FILE_HANDLES, _LOG_FILE_HANDLE_COUNTS, _LOGDIR, _LOG_ROTATE_SIZE
    if not _LOGDIR:
        from django.conf import settings

        _LOGDIR = settings.LOG_DIR
        _LOG_ROTATE_SIZE = max(1000, settings.CHANNEL_LOG_ROTATE_SIZE)

    filename = os.path.join(_LOGDIR, filename)
    if filename in _LOG_FILE_HANDLES:
        _LOG_FILE_HANDLE_COUNTS[filename] += 1
        if _LOG_FILE_HANDLE_COUNTS[filename] > _LOG_FILE_HANDLE_RESET:
            # close/refresh handle
            _LOG_FILE_HANDLES[filename].close()
            del _LOG_FILE_HANDLES[filename]
        else:
            # return cached handle
            return _LOG_FILE_HANDLES[filename]
    try:
        filehandle = EvenniaLogFile.fromFullPath(filename, rotateLength=_LOG_ROTATE_SIZE)
        # filehandle = open(filename, "a+")  # append mode + reading
        _LOG_FILE_HANDLES[filename] = filehandle
        _LOG_FILE_HANDLE_COUNTS[filename] = 0
        return filehandle
    except IOError:
        log_trace()
    return None


def log_file(msg, filename="game.log"):
    """
    Arbitrary file logger using threads.

    Args:
        msg (str): String to append to logfile.
        filename (str, optional): Defaults to 'game.log'. All logs
            will appear in the logs directory and log entries will start
            on new lines following datetime info.

    """

    def callback(filehandle, msg):
        """Writing to file and flushing result"""
        msg = "\n%s [-] %s" % (timeformat(), msg.strip())
        filehandle.write(msg)
        # since we don't close the handle, we need to flush
        # manually or log file won't be written to until the
        # write buffer is full.
        filehandle.flush()

    def errback(failure):
        """Catching errors to normal log"""
        log_trace()

    # save to server/logs/ directory
    filehandle = _open_log_file(filename)
    if not filehandle:
        return
    if clock.loop_running():
        # normal path: offload the blocking write off the reactor thread
        _future_errback(clock.defer_to_thread(callback, filehandle, msg), errback)
    else:
        # no running loop (early boot, synchronous test setUp): deferring would
        # raise "no running event loop" or queue on a loop that never runs and
        # drop the line. Write inline instead.
        try:
            callback(filehandle, msg)
        except Exception:
            log_trace()


def log_file_exists(filename="game.log"):
    """
    Determine if a log-file already exists.

    Args:
        filename (str): The filename (within the log-dir).

    Returns:
        bool: If the log file exists or not.

    """
    global _LOGDIR
    if not _LOGDIR:
        from django.conf import settings

        _LOGDIR = settings.LOG_DIR

    filename = os.path.join(_LOGDIR, filename)
    return os.path.exists(filename)


def rotate_log_file(filename="game.log", num_lines_to_append=None):
    """
    Force-rotate a log-file, without

    Args:
        filename (str): The log file, located in settings.LOG_DIR.
        num_lines_to_append (int, optional): Include N number of
            lines from previous file in new one. If `None`, use default.
            Set to 0 to include no lines.

    """
    if log_file_exists(filename):
        file_handle = _open_log_file(filename)
        if file_handle:
            file_handle.rotate(num_lines_to_append=num_lines_to_append)


_LOG_PRUNE_LAST_RUN = 0


def prune_rotated_logs(force=False):
    """
    Delete old rotated log backups in settings.LOG_DIR.

    Keeps at most LOG_ROTATED_MAX_BACKUPS newest rotated files per base log
    name and removes any older than LOG_ROTATED_RETENTION_DAYS. The active
    log files (e.g. server.log) are never touched.

    Args:
        force (bool): If True, run even if LOG_ROTATED_PRUNE_MIN_INTERVAL has
            not elapsed since the last prune.

    Returns:
        int: Number of files deleted.

    """
    global _LOGDIR, _LOG_PRUNE_LAST_RUN

    from django.conf import settings

    retention_days = getattr(settings, "LOG_ROTATED_RETENTION_DAYS", 14)
    max_backups = getattr(settings, "LOG_ROTATED_MAX_BACKUPS", 30)
    prune_names = getattr(
        settings,
        "LOG_ROTATED_PRUNE_NAMES",
        ("server.log", "portal.log", "http_requests.log", "lockwarnings.log"),
    )
    min_interval = getattr(settings, "LOG_ROTATED_PRUNE_MIN_INTERVAL", 3600)

    if retention_days <= 0 and max_backups <= 0:
        return 0

    now = time.time()
    if not force and (now - _LOG_PRUNE_LAST_RUN) < max(0, min_interval):
        return 0

    if not _LOGDIR:
        _LOGDIR = settings.LOG_DIR

    log_dir = _LOGDIR
    if not os.path.isdir(log_dir):
        return 0

    cutoff = now - (retention_days * 86400) if retention_days > 0 else None
    deleted = 0

    for base_name in prune_names:
        prefix = f"{base_name}."
        rotated = []
        for entry in os.listdir(log_dir):
            if not entry.startswith(prefix):
                continue
            path = os.path.join(log_dir, entry)
            try:
                if os.path.isfile(path):
                    rotated.append((os.path.getmtime(path), path))
            except OSError:
                # file vanished between listdir and stat (e.g. the portal and
                # server processes both prune at startup)
                continue

        rotated.sort(reverse=True)
        for index, (mtime, path) in enumerate(rotated):
            too_old = cutoff is not None and mtime < cutoff
            too_many = max_backups > 0 and index >= max_backups
            if not (too_old or too_many):
                continue
            try:
                os.remove(path)
                deleted += 1
            except OSError:
                pass

    _LOG_PRUNE_LAST_RUN = now
    return deleted


def delete_log_file(filename):
    """
    Delete a log file

    Args:
       filename(str): The name of the log file, located in settings.LOG_DIR
    """
    if log_file_exists(filename):
        global _LOGDIR
        if not _LOGDIR:
            from django.conf import settings

            _LOGDIR = settings.LOG_DIR

        filename = os.path.join(_LOGDIR, filename)
        os.remove(filename)


def tail_log_file(filename, offset, nlines, callback=None):
    """
    Return the tail of the log file.

    Args:
        filename (str): The name of the log file, presumed to be in
            the Evennia log dir.
        offset (int): The line offset *from the end of the file* to start
            reading from. 0 means to start at the latest entry.
        nlines (int): How many lines to return, counting backwards
            from the offset. If file is shorter, will get all lines.
        callback (callable, optional): A function to manage the result of the
            asynchronous file access. This will get a list of lines. If unset,
            the tail will happen synchronously.

    Returns:
        lines (deferred or list): This will be a deferred if `callable` is given,
            otherwise it will be a list with The nline entries from the end of the file, or
            all if the file is shorter than nlines.

    """

    def seek_file(filehandle, offset, nlines, callback):
        """step backwards in chunks and stop only when we have enough lines"""
        lines_found = []
        buffer_size = 4098
        block_count = -1
        while len(lines_found) < (offset + nlines):
            try:
                # scan backwards in file, starting from the end
                filehandle.seek(block_count * buffer_size, os.SEEK_END)
            except IOError:
                # file too small for this seek, take what we've got
                filehandle.seek(0)
                lines_found = filehandle.readlines()
                break
            lines_found = filehandle.readlines()
            block_count -= 1
        # return the right number of lines
        lines_found = lines_found[-nlines - offset : -offset if offset else None]
        if callback:
            callback(lines_found)
            return None
        else:
            return lines_found

    def errback(failure):
        """Catching errors to normal log"""
        log_trace()

    filehandle = _open_log_file(filename)
    if filehandle:
        if callback:
            return _future_errback(
                clock.defer_to_thread(seek_file, filehandle, offset, nlines, callback),
                errback,
            )
        else:
            return seek_file(filehandle, offset, nlines, callback)
    else:
        return None
