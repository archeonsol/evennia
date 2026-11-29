"""
This module defines handlers for storing sessions when handles
sessions of users connecting to the server.

There are two similar but separate stores of sessions:

- ServerSessionHandler - this stores generic game sessions
     for the game. These sessions has no knowledge about
     how they are connected to the world.
- PortalSessionHandler - this stores sessions created by
     twisted protocols. These are dumb connectors that
     handle network communication but holds no game info.

"""

import itertools
import os
import time
import traceback
from codecs import decode as codecs_decode
from collections import deque

from django.conf import settings
from django.utils.translation import gettext as _

import evennia
from evennia.commands.cmdhandler import CMD_LOGINSTART
from evennia.console import watch as _watch
from evennia.server.portal import amp
from evennia.server.protocol import is_client_command
from evennia.server.service_registry import IMMEDIATE_RESULT
from evennia.server.signals import (
    SIGNAL_ACCOUNT_POST_FIRST_LOGIN,
    SIGNAL_ACCOUNT_POST_LAST_LOGOUT,
    SIGNAL_ACCOUNT_POST_LOGIN,
    SIGNAL_ACCOUNT_POST_LOGOUT,
)
from evennia.utils.logger import log_err, log_trace, log_warn
from evennia.utils.utils import (
    callables_from_module,
    class_from_module,
    delay,
    is_iter,
    is_veto,
    make_iter,
)


def _send_admin_to_portal(session, **kwargs):
    bus = getattr(evennia.EVENNIA_SERVER_SERVICE, "portal_bus", None)
    if not bus:
        bus = getattr(evennia.EVENNIA_SERVER_SERVICE, "amp_protocol", None)
    if not bus:
        return IMMEDIATE_RESULT
    return bus.send_AdminServer2Portal(session, **kwargs)


# delayed imports
_AccountDB = None
_ServerSession = None
_ServerSession_PATH = None
_ServerConfig = None
_ScriptDB = None
_OOB_HANDLER = None

_ERR_BAD_UTF8 = _("Your client sent an incorrect UTF-8 sequence.")


class DummySession(object):
    sessid = 0


DUMMYSESSION = DummySession()

_MODEL_MAP = None
_FUNCPARSER = None


class _FrameKeyTooDeep(Exception):
    """Raised when a frame nests past the grouping-key depth budget."""


_MAX_FRAME_KEY_DEPTH = 12


def _output_frame_key(value, _depth=0):
    """Return a hashable key matching the final JSON meaning of an output frame.

    Frames nesting past ``_MAX_FRAME_KEY_DEPTH`` raise instead of producing a
    truncated key: a truncated key could group two different frames and deliver
    the wrong one to a session. ``_safe_frame_key`` turns that into "deliver
    this frame alone".
    """
    if _depth > _MAX_FRAME_KEY_DEPTH:
        raise _FrameKeyTooDeep
    if isinstance(value, dict):
        return (
            "dict",
            tuple(
                sorted((key, _output_frame_key(item, _depth + 1)) for key, item in value.items())
            ),
        )
    if isinstance(value, (list, tuple)):
        return ("list", tuple(_output_frame_key(item, _depth + 1) for item in value))
    if isinstance(value, float):
        return ("float", repr(value))
    return (type(value).__name__, value)


#: How many inputs a session whose login is waiting for its turn may have held for it.
#: The wait is a few loop turns; a client that sends more than this meanwhile is not typing.
_MAX_HELD_INPUT = 200

#: An outbuf flush turn at least this long (seconds) logs its slowest sends.
_SLOW_OUTBUF_TURN = 0.1
#: How many sends a slow-turn log line names.
_SLOW_OUTBUF_SENDS = 5


def _log_slow_outbuf_turn(total, prepare, clean, sends, session_count):
    """Name a slow flush turn's costliest sends by frame command keys, never content.

    ``sends`` holds ``(seconds, frame, recipient_count)`` per publication; the
    send time includes packing the frame for the Portal.
    """
    slowest = sorted(sends, key=lambda send: send[0], reverse=True)[:_SLOW_OUTBUF_SENDS]
    named = ", ".join(
        f"{'+'.join(sorted(str(key) for key in frame))} x{recipients} {seconds * 1000:.0f}ms"
        for seconds, frame, recipients in slowest
    )
    log_warn(
        f"Slow outbuf flush: {total * 1000:.0f}ms, {len(sends)} send(s) to "
        f"{session_count} session(s); prepare {prepare * 1000:.0f}ms, "
        f"clean {clean * 1000:.0f}ms; slowest sends: {named}"
    )


def _safe_frame_key(value):
    """Return a usable grouping/cache key, or ``None`` when none can be built.

    A structural key can be constructed and still be unhashable (a ``set`` or
    dict-view leaf, a custom object with a raising ``__hash__``), and raw
    frames additionally pass through values cleaning would have normalised.
    Callers must treat ``None`` as "deliver this frame alone" rather than
    hashing it; one bad frame must never abort a whole flush turn.
    """
    try:
        key = _output_frame_key(value)
        hash(key)
    except Exception:
        return None
    return key


def _contains_bytes(value):
    """Return whether cleaning *value* may depend on a session encoding."""
    if isinstance(value, bytes):
        return True
    if isinstance(value, dict):
        return any(_contains_bytes(key) or _contains_bytes(item) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(_contains_bytes(item) for item in value)
    return False


def _narrative_nodes(payload):
    """Return node dicts from a canonical ``narrative`` arg, or ``None`` to ship atomically.

    ``deliver_node`` sends ``([node, ...], {})``. Contiguous deliveries to the
    same session can share one frame because the client's narrative outputfunc
    already accepts a list of nodes. Anything else -- the legacy bare-dict
    shape, non-dict nodes, extra metadata -- keeps its exact
    one-frame-per-call semantics rather than being guessed at.
    """
    if not isinstance(payload, (list, tuple)) or len(payload) != 2:
        return None
    nodes, meta = payload
    if meta or not isinstance(nodes, (list, tuple)) or not nodes:
        return None
    if not all(isinstance(node, dict) for node in nodes):
        return None
    return list(nodes)


# input handlers

_INPUT_FUNCS = {}
for modname in make_iter(settings.INPUT_FUNC_MODULES):
    _INPUT_FUNCS.update(callables_from_module(modname))


def delayed_import():
    """
    Helper method for delayed import of all needed entities.

    """
    global _ServerSession, _ServerSession_PATH, _AccountDB, _ServerConfig, _ScriptDB
    # Re-resolve when the setting changes: override_settings (notably the
    # test classes' DEFAULT_SETTINGS) can point SERVER_SESSION_CLASS
    # somewhere else after the first call, and a stale cache silently hands
    # every later session the wrong class. class_from_module is cached.
    if not _ServerSession or _ServerSession_PATH != settings.SERVER_SESSION_CLASS:
        # we allow optional arbitrary serversession class for overloading
        _ServerSession = class_from_module(settings.SERVER_SESSION_CLASS)
        _ServerSession_PATH = settings.SERVER_SESSION_CLASS
    if not _AccountDB:
        from evennia.accounts.models import AccountDB as _AccountDB
    if not _ServerConfig:
        from evennia.server.models import ServerConfig as _ServerConfig
    if not _ScriptDB:
        from evennia.scripts.models import ScriptDB as _ScriptDB
    # including once to avoid warnings in Python syntax checkers
    assert _ServerSession, "ServerSession class could not load"
    assert _AccountDB, "AccountDB class could not load"
    assert _ServerConfig, "ServerConfig class could not load"
    assert _ScriptDB, "ScriptDB class c ould not load"


# -----------------------------------------------------------
# SessionHandler base class
# ------------------------------------------------------------


_LOGGED_UNDECLARED = set()
#: Caller frames named in the log, counted from the first frame outside
#: ``_MESSAGING_PATHS``. A game ``msg`` override is one of them.
_UNDECLARED_CALLER_FRAMES = 6
_EVENNIA_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
#: Engine message and session code between a ``msg`` call and ``data_out``.
_MESSAGING_PATHS = tuple(
    os.path.join(_EVENNIA_DIR, *path.split("/"))
    for path in (
        "server/session.py",
        "server/serversession.py",
        "server/sessionhandler.py",
        "narrative/",
        "objects/mixins/messaging.py",
    )
)


def _log_undeclared(session, names):
    """Log each undeclared command name once per process, with its call site.

    Later drops of a logged name are silent, so the one line names the
    frames that sent it.

    Args:
        session (Session): The session the command was sent to.
        names (list): Command names that are not declared.
    """
    callers = None
    for name in names:
        if name in _LOGGED_UNDECLARED:
            continue
        _LOGGED_UNDECLARED.add(name)
        if callers is None:
            outward = reversed(traceback.extract_stack())
            frames = list(
                itertools.islice(
                    itertools.dropwhile(
                        lambda frame: frame.filename.startswith(_MESSAGING_PATHS), outward
                    ),
                    _UNDECLARED_CALLER_FRAMES,
                )
            )
            callers = "\n".join(
                f"  {frame.filename}:{frame.lineno} in {frame.name}" for frame in frames
            )
        log_err(
            f"Dropped undeclared client command {name!r} sent to session "
            f"{getattr(session, 'sessid', None)}. Register it with register_event "
            f"or register_outputfunc to send it. Sent from:\n{callers}"
        )


class SessionHandler(dict):
    """
    This handler holds a stack of sessions.

    """

    def __getitem__(self, key):
        """
        Clean out None-sessions automatically.

        """
        if None in self:
            del self[None]
        return super().__getitem__(key)

    def get(self, key, default=None):
        """
        Clean out None-sessions automatically.

        """
        if None in self:
            del self[None]
        return super().get(key, default)

    def __setitem__(self, key, value):
        """
        Don't assign None sessions"

        """
        if key is not None:
            super().__setitem__(key, value)

    def __contains__(self, key):
        """
        None-keys are not accepted.

        """
        return False if key is None else super().__contains__(key)

    def get_sessions(self, include_unloggedin=False):
        """
        Returns the connected session objects.

        Args:
            include_unloggedin (bool, optional): Also list Sessions
                that have not yet authenticated.

        Returns:
            sessions (list): A list of `Session` objects.

        """
        if include_unloggedin:
            return list(self.values())
        else:
            return [session for session in self.values() if session.logged_in]

    def get_all_sync_data(self):
        """
        Create a dictionary of sessdata dicts representing all
        sessions in store.

        Returns:
            syncdata (dict): A dict of sync data.

        """
        return dict((sessid, sess.get_sync_data()) for sessid, sess in self.items())

    def clean_senddata(self, session, kwargs):
        """
        Clean up data for sending across the AMP wire. Also apply the
        FuncParser using callables from `settings.FUNCPARSER_OUTGOING_MESSAGES_MODULES`.

        Args:
            session (Session): The relevant session instance.
            kwargs (dict) Each keyword represents a send-instruction, with the keyword itself being
                the name of the instruction (like "text"). Suitable values for each keyword are:
                - arg                ->  [[arg], {}]
                - [args]             ->  [[args], {}]
                - {kwargs}           ->  [[], {kwargs}]
                - [args, {kwargs}]   ->  [[arg], {kwargs}]
                - [[args], {kwargs}] ->  [[args], {kwargs}]

        Returns:
            kwargs (dict): A cleaned dictionary of cmdname:[[args],{kwargs}] pairs,
            where the keys, args and kwargs have all been converted to
            send-safe entities (strings or numbers), and funcparser parsing has been
            applied.

        """
        global _FUNCPARSER
        if not _FUNCPARSER:
            from evennia.utils.funcparser import FuncParser

            _FUNCPARSER = FuncParser(
                settings.FUNCPARSER_OUTGOING_MESSAGES_MODULES, raise_errors=True
            )

        options = kwargs.pop("options", None) or {}
        raw = options.get("raw", False)
        strip_inlinefunc = options.get("strip_inlinefunc", False)

        def _utf8(data):
            if isinstance(data, bytes):
                try:
                    data = codecs_decode(data, session.protocol_flags["ENCODING"])
                except LookupError:
                    # wrong encoding set on the session. Set it to a safe one
                    session.protocol_flags["ENCODING"] = "utf-8"
                    data = codecs_decode(data, "utf-8")
                except UnicodeDecodeError:
                    # incorrect unicode sequence
                    session.sendLine(_ERR_BAD_UTF8)
                    data = ""

            return data

        def _validate(data):
            """
            Helper function to convert data to AMP-safe values.

            """
            if isinstance(data, dict):
                newdict = {}
                for key, part in data.items():
                    newdict[key] = _validate(part)
                return newdict
            elif is_iter(data):
                return [_validate(part) for part in data]
            elif isinstance(data, (str, bytes)):
                data = _utf8(data)

                if (
                    settings.FUNCPARSER_PARSE_OUTGOING_MESSAGES_ENABLED
                    and not raw
                    and isinstance(self, ServerSessionHandler)
                ):
                    # only apply funcparser on the outgoing path (sessionhandler->)
                    data = _FUNCPARSER.parse(data, strip=strip_inlinefunc, session=session)

                return str(data)
            elif (
                hasattr(data, "id")
                and hasattr(data, "db_date_created")
                and hasattr(data, "__dbclass__")
            ):
                # convert database-object to their string representation.
                return _validate(str(data))
            else:
                return data

        rkwargs = {}
        for key, data in kwargs.items():
            key = _validate(key)
            if not data:
                if key == "text":
                    # we don't allow sending text = None, this must mean
                    # that the text command is not to be used.
                    continue
                rkwargs[key] = [[], {}]
            elif isinstance(data, dict):
                rkwargs[key] = [[], _validate(data)]
            elif is_iter(data):
                data = tuple(data)
                if isinstance(data[-1], dict):
                    if len(data) == 2:
                        if is_iter(data[0]):
                            rkwargs[key] = [_validate(data[0]), _validate(data[1])]
                        else:
                            rkwargs[key] = [[_validate(data[0])], _validate(data[1])]
                    else:
                        rkwargs[key] = [_validate(data[:-1]), _validate(data[-1])]
                else:
                    rkwargs[key] = [_validate(data), {}]
            else:
                rkwargs[key] = [[_validate(data)], {}]
            rkwargs[key][1]["options"] = dict(options)
        # make sure that any "prompt" message will be processed last
        # by moving it to the end
        if "prompt" in rkwargs:
            prompt = rkwargs.pop("prompt")
            rkwargs["prompt"] = prompt
        # opt-in typed validation against the outputfunc catalog (log-only; the
        # frame is still sent). Off by default so the hot path pays nothing.
        if getattr(settings, "VALIDATE_OUTPUT_FRAMES", False):
            from evennia.server.protocol.outputfuncs import validate_frame

            ok, err = validate_frame(rkwargs)
            if not ok:
                from evennia.utils import logger

                logger.log_warn(f"output frame failed schema validation: {err}")
        return rkwargs


# ------------------------------------------------------------
# Server-SessionHandler class
# ------------------------------------------------------------


class ServerSessionHandler(SessionHandler):
    """
    This object holds the stack of sessions active in the game at any time.

    A session register with the handler in two steps, first by registering itself with the connect()
    method. This indicates an non-authenticated session. Whenever the session is authenticated the
    session together with the related account is sent to the login() method.

    """

    # AMP communication methods

    def __init__(self, *args, **kwargs):
        """
        Init the handler.

        """
        super().__init__(*args, **kwargs)
        evennia.server_data = {"servername": settings.SERVERNAME}
        # will be set on psync
        self.portal_start_time = 0.0
        # per-session outbound message buffer for batching (sessid -> [kwargs, ...])
        self._outbuf = {}
        self._outbuf_flush_scheduled = False
        # bot connect requests awaiting confirmed publication (see
        # retry_pending_bot_sessions)
        self._pending_bot_sessions = {}
        # logins whose second half waits for a loop turn of its own (see
        # portal_connect): sessid -> (session, input held until it runs), and the
        # order they run in
        self._restoring = {}
        self._restore_queue = deque()
        self._restore_scheduled = False

    def clear(self):
        """Forget every session, and every login still waiting for its turn."""
        super().clear()
        self._restoring.clear()
        self._restore_queue.clear()

    def _run_cmd_login(self, session):
        """
        Launch the CMD_LOGINSTART command. This is wrapped
        for delays.

        """
        if not session.logged_in:
            self.data_in(session, text=[[CMD_LOGINSTART], {}])

    def portal_connect(self, portalsessiondata, *, defer_login=False):
        """
        Called by Portal when a new session has connected.
        Creates a new, unlogged-in game session.

        Args:
            portalsessiondata (dict): a dictionary of all property:value
                keys defining the session and which is marked to be
                synced.
            defer_login (bool, optional): For a session that arrives already
                authenticated, do the first half of the login now and the second
                half (`account.at_post_login`, which puppets the character and
                shows the room) in a loop turn of its own. The bus asks this when
                it admits several such sessions at once: one callback that logs in
                twenty players held the reactor for 2.9 s on production. Input that
                reaches the session meanwhile is held and handed to it afterwards.

        Notes:
            An exception while admitting the session, a game login hook included,
            is logged and drops that session only. It must not reach the bus, which
            would fail the whole sync and replay the same session on every retry.

        """
        delayed_import()
        global _ServerSession, _AccountDB, _ScriptDB

        sess = _ServerSession()
        sess.sessionhandler = self
        sess.load_sync_data(portalsessiondata)
        try:
            self._admit_session(sess, defer_login)
        except Exception:
            log_trace(f"session {sess.sessid}: its connection failed; dropping it")
            self._drop_failed_session(sess)

    def _admit_session(self, sess, defer_login):
        """Register a newly connected session and log it in if it arrives authenticated."""
        sess.at_sync()
        # validate all scripts
        # _ScriptDB.objects.validate()
        self[sess.sessid] = sess

        if sess.logged_in and sess.uid:
            # Session is already logged in. This can happen in the
            # case of auto-authenticating protocols like SSH or
            # webclient's session sharing
            account = _AccountDB.objects.get_account_from_uid(sess.uid)
            if account:
                # this will set account.is_connected too
                if defer_login:
                    nsess = self._login_begin(sess, account, force=True)
                    if nsess is not None:
                        self._defer_login(sess, account, nsess)
                else:
                    self.login(sess, account, force=True)
                return
            else:
                sess.logged_in = False
                sess.uid = None

        # show the first login command, may delay slightly to allow
        # the handshakes to finish.
        delay(settings.DELAY_CMD_LOGINSTART, self._run_cmd_login, sess)

    def portal_session_sync(self, portalsessiondata):
        """
        Called by Portal when it wants to update a single session (e.g.
        because of all negotiation protocols have finally replied)

        Args:
            portalsessiondata (dict): a dictionary of all property:value
                keys defining the session and which is marked to be
                synced.

        """
        sessid = portalsessiondata.get("sessid")
        session = self.get(sessid)
        if session:
            # since some of the session properties may have had
            # a chance to change already before the portal gets here
            # the portal doesn't send all sessiondata but only
            # ones which should only be changed from portal (like
            # protocol_flags etc)
            session.load_sync_data(portalsessiondata)

    def portal_sessions_sync(self, portalsessionsdata, restart_mode="reload"):
        """
        Syncing all session ids of the portal with the ones of the
        server. This is instantiated by the portal when reconnecting.

        Args:
            portalsessionsdata (dict): A dictionary
              `{sessid: {property:value},...}` defining each session and
              the properties in it which should be synced.

        Notes:
            A session that raises while it is restored is logged and dropped, and
            the others are restored. This runs once per Server process, so an
            exception from here would leave the bus unready until a restart.

        """
        delayed_import()
        global _ServerSession, _AccountDB, _ServerConfig, _ScriptDB

        self.clear()

        for sessid, sessdict in portalsessionsdata.items():
            sess = _ServerSession()
            sess.sessionhandler = self
            sess.load_sync_data(sessdict)
            try:
                if sess.uid:
                    sess.account = _AccountDB.objects.get_account_from_uid(sess.uid)
                    # invariant: a synced session carrying a uid is authenticated. Guard
                    # against a logged_in flag that got dropped in transit (would land
                    # the player back at the connect screen after a reload).
                    sess.logged_in = True
                self[sessid] = sess
                sess.at_sync()
            except Exception:
                log_trace(f"session {sessid}: restoring it failed; dropping it")
                self._drop_failed_session(sess)

        # Process-start restoration is separate from transport reconciliation.
        evennia.EVENNIA_SERVER_SERVICE.at_post_portal_sync(restart_mode)
        # announce the reconnection
        if settings.BROADCAST_SERVER_RESTART_MESSAGES:
            self.announce_all(_(" ... Server restarted."))

    def portal_disconnect(self, session):
        """
        Called from Portal when Portal session closed from the portal
        side. There is no message to report in this case.

        Args:
            session (Session): The Session to disconnect

        """
        # disconnect us without calling Portal since
        # Portal already knows.
        try:
            self.disconnect(session, reason="", sync_portal=False)
        except Exception:
            log_trace(f"session {session.sessid}: its disconnect failed; removing it")
            self._remove_session(session)

    def portal_disconnect_all(self):
        """
        Called from Portal when Portal is closing down. All
        Sessions should die. The Portal should not be informed.

        """
        # set a watchdog to avoid self.disconnect from deleting
        # the session while we are looping over them
        self._disconnect_all = True
        for session in self.values():
            session.disconnect()
        del self._disconnect_all

    # server-side access methods

    def start_bot_session(self, protocol_path, configdict):
        """
        This method allows the server-side to force the Portal to
        create a new bot session.

        Args:
            protocol_path (str): The  full python path to the bot's
                class.
            configdict (dict): This dict will be used to configure
                the bot (this depends on the bot protocol).

        Returns:
            PublicationResult: Admission and publication status of the request.
                Publication is not application: a request that does not land is
                re-sent by `retry_pending_bot_sessions`.

        Examples:
            start_bot_session("evennia.server.portal.irc.IRCClient",
                              {"uid":1,  "botname":"evbot", "channel":"#evennia",
                               "network:"irc.freenode.net", "port": 6667})

        Notes:
            The new session will use the supplied account-bot uid to
            initiate an already logged-in connection. The Portal will
            treat this as a normal connection and henceforth so will
            the Server.

        """
        key = (protocol_path, configdict.get("uid"))
        self._pending_bot_sessions[key] = (protocol_path, dict(configdict))
        return self._publish_bot_session(key)

    def _publish_bot_session(self, key):
        """Publish one queued bot request and clear it once it lands.

        Args:
            key (tuple): `(protocol_path, uid)` identifying the request.

        Returns:
            PublicationResult: Admission and publication status of the frame.

        """
        protocol_path, configdict = self._pending_bot_sessions[key]
        result = evennia.EVENNIA_SERVER_SERVICE.portal_bus.send_AdminServer2Portal(
            DUMMYSESSION,
            operation=amp.SCONN,
            protocol_path=protocol_path,
            config=configdict,
        )
        result.addCallback(lambda _entry_id: self._pending_bot_sessions.pop(key, None))
        return result

    def _bot_session_live(self, uid):
        """Report whether a bot account already holds a Server session.

        Args:
            uid (int): Account id the bot connects as.

        Returns:
            bool: True when a session for that account is already registered.

        """
        return uid is not None and any(session.uid == uid for session in self.values())

    def retry_pending_bot_sessions(self):
        """Re-request bot sessions whose frame never reached the Portal.

        A bot starts from `run_init_hooks`, which runs while the bus is still
        negotiating its generation. A generation change in that window discards
        the queued frame ("connection generation replaced") and nothing retries
        it, so the bot stays dead until the next Server start. The Server bus
        calls this once it is ready.

        Requests are dropped rather than re-sent when the bot already holds a
        session, so a reconnect that beat the retry is not connected twice.

        """
        for key in list(self._pending_bot_sessions):
            if self._bot_session_live(key[1]):
                self._pending_bot_sessions.pop(key, None)
                continue
            self._publish_bot_session(key)

    def portal_restart_server(self):
        """
        Called by server when reloading. We tell the portal to start a new server instance.

        """
        evennia.EVENNIA_SERVER_SERVICE.portal_bus.send_AdminServer2Portal(
            DUMMYSESSION, operation=amp.SRELOAD
        )

    def portal_reset_server(self):
        """
        Called by server when reloading. We tell the portal to start a new server instance.

        """
        evennia.EVENNIA_SERVER_SERVICE.portal_bus.send_AdminServer2Portal(
            DUMMYSESSION, operation=amp.SRESET
        )

    def portal_shutdown(self):
        """
        Called by server when it's time to shut down (the portal will shut us down and then shut
        itself down)

        """
        evennia.EVENNIA_SERVER_SERVICE.portal_bus.send_AdminServer2Portal(
            DUMMYSESSION, operation=amp.PSHUTD
        )

    def login(self, session, account, force=False, testmode=False):
        """
        Log in the previously unloggedin session and the account we by now should know is connected
        to it. After this point we assume the session to be logged in one way or another.

        Args:
            session (Session): The Session to authenticate.
            account (Account): The Account identified as associated with this Session.
            force (bool): Login also if the session thinks it's already logged in
                (this can happen for auto-authenticating protocols)
            testmode (bool, optional): This is used by unittesting for
                faking login without any AMP being actually active.

        """
        nsess = self._login_begin(session, account, force=force, testmode=testmode)
        if nsess is not None:
            self._login_finish(session, account, nsess)

    def _login_begin(self, session, account, *, force=False, testmode=False):
        """
        First half of a login: the session becomes the account's, authenticated.

        Everything that has to be true for the session to be counted as logged in. The
        second half (`_login_finish`) puppets the character and shows the room, which
        is the dear part; `login` runs both back to back.

        Returns:
            int or None: How many sessions the account has, this one included, or
                None when the login did not go on (already logged in, or vetoed).

        """
        if session.logged_in and not force:
            # don't log in a session that is already logged in.
            return None

        account.is_connected = True

        # sets up and assigns all properties on the session
        session.at_login(account)

        # account init
        account.at_post_load()

        # at_pre_login may veto by returning False (or other non-None falsy);
        # None / True allow the login. On veto the session is disconnected;
        # the override is responsible for messaging the reason. Failed auth
        # is signaled separately via at_failed_login, so a veto here is a
        # deliberate refusal (banned account, IP block, etc.).
        if is_veto(account.at_pre_login()):
            # Tell the shell the session ended on purpose: a bare socket
            # close reads as a dropped connection and a resumable client
            # reconnects, re-hitting the veto forever. Emitted here, to the
            # vetoing session alone, because an account-level send would
            # reach that account's other live sessions too. disconnect()
            # flushes this frame before the socket closes.
            session.msg(logout=("login refused",))
            self.disconnect(session, reason="Login refused.")
            # If this was the only session for the account, undo is_connected.
            if not self.sessions_from_account(account):
                account.is_connected = False
            return None

        # Check if this is the first time the *account* logs in. Fires AFTER
        # at_pre_login so a vetoed login does not consume the FIRST_LOGIN flag.
        if account.db.FIRST_LOGIN:
            account.at_first_login()
            del account.db.FIRST_LOGIN

        if settings.MULTISESSION_MODE == 0:
            # disconnect all previous sessions.
            self.disconnect_duplicate_sessions(session)

        nsess = len(self.sessions_from_account(account))
        string = "Logged in: {account} {address} ({nsessions} session(s) total)"
        string = string.format(account=account, address=session.address, nsessions=nsess)
        session.log(string)
        session.logged_in = True
        # sync the portal to the session
        if not testmode:
            evennia.EVENNIA_SERVER_SERVICE.portal_bus.send_AdminServer2Portal(
                session,
                operation=amp.SLOGIN,
                sessiondata={"logged_in": True, "uid": session.uid},
            )
        return nsess

    def _login_finish(self, session, account, nsess):
        """Second half of a login: the account's own hook, then the signals."""
        account.at_post_login(session=session)
        if nsess < 2:
            SIGNAL_ACCOUNT_POST_FIRST_LOGIN.send(sender=account, session=session)
        SIGNAL_ACCOUNT_POST_LOGIN.send(sender=account, session=session)

    def _defer_login(self, session, account, nsess):
        """
        Hold the second half of a login until its session's own loop turn.

        The session is registered and authenticated, so it counts as the account's and
        the Portal's view of it is true. Input for it is held (see `data_in`) so that no
        command reaches it before the character is puppeted.
        """
        self._restoring[session.sessid] = (session, [])
        self._restore_queue.append((session, account, nsess))
        self._schedule_restore()

    def _schedule_restore(self):
        """Ask the loop for one callback to run the next waiting login."""
        if self._restore_scheduled or not self._restore_queue:
            return
        self._restore_scheduled = True
        from evennia.utils import clock

        clock.call_later(0, self._restore_next, _task_kind="transport")

    def _restore_next(self):
        """Run the next waiting login, then ask for a callback for the one after."""
        self._restore_scheduled = False
        try:
            while self._restore_queue:
                session, account, nsess = self._restore_queue.popleft()
                held = self._restoring.get(session.sessid)
                if held is None or held[0] is not session:
                    continue  # it went while it waited
                if self.get(session.sessid) is not session:
                    continue
                self._restore_finish(session, account, nsess)
                break
        finally:
            self._schedule_restore()

    def _restore_finish(self, session, account, nsess):
        """Finish one deferred login and hand the session the input held for it."""
        try:
            self._login_finish(session, account, nsess)
        except Exception:
            log_trace(f"session {session.sessid}: the second half of its login failed")
            self._drop_failed_session(session)
            return
        entry = self._restoring.pop(session.sessid, None)
        held = entry[1] if entry is not None and entry[0] is session else []
        for kwargs in held:
            if self.get(session.sessid) is not session:
                break
            try:
                session.data_in(**kwargs)
            except Exception:
                log_trace(f"session {session.sessid}: input held during its login failed")

    def _forget_restore(self, session):
        """Drop the wait of a session that is going, so its input is not held for good."""
        held = self._restoring.get(session.sessid)
        if held is not None and held[0] is session:
            del self._restoring[session.sessid]

    def _drop_failed_session(self, session):
        """
        End a session whose admission, restore or login raised, however far it got.

        The ordinary disconnect runs first, so the puppet is released and the logout
        hooks fire. A broken account can make those raise too; the session is then
        removed without them. The Portal is told to close the socket either way.
        """
        reason = "Login failed."
        self._forget_restore(session)
        if self.get(session.sessid) is session:
            try:
                self.disconnect(session, reason=reason)
                return
            except Exception:
                log_trace(f"session {session.sessid}: its disconnect failed; removing it")
                self._remove_session(session)
        _send_admin_to_portal(session, operation=amp.SDISCONN, reason=reason)

    def _remove_session(self, session):
        """
        Unregister a session whose `disconnect` raised part way.

        Runs no session or account hooks. A puppet forgets the session by itself once
        it is gone from this handler.
        """
        self._forget_restore(session)
        if self.get(session.sessid) is session:
            del self[session.sessid]
        self._outbuf.pop(session.sessid, None)
        session.logged_in = False
        account = session.account
        if account:
            try:
                if not self.sessions_from_account(account):
                    account.is_connected = False
            except Exception:
                log_trace(f"session {session.sessid}: its account stays marked connected")

    def disconnect(self, session, reason="", sync_portal=True):
        """
        Called from server side to remove session and inform portal
        of this fact.

        Args:
            session (Session): The Session to disconnect.
            reason (str, optional): A motivation for the disconnect.
            sync_portal (bool, optional): Sync the disconnect to
                Portal side. This should be done unless this was
                called by self.portal_disconnect().

        """
        session = self.get(session.sessid)
        if not session:
            return
        self._forget_restore(session)

        # A watch outlives nothing. Ending it here writes its closing audit row
        # while the session is still around to be named in it.
        if _watch.WATCHES:
            _watch.stop_session(session.sessid)

        if hasattr(session, "account") and session.account:
            # only log accounts logging off
            nsess = len(self.sessions_from_account(session.account)) - 1
            sreason = " ({})".format(reason) if reason else ""
            string = "Logged out: {account} {address} ({nsessions} sessions(s) remaining){reason}"
            string = string.format(
                reason=sreason,
                account=session.account,
                address=session.address,
                nsessions=nsess,
            )
            session.log(string)

            if nsess == 0:
                SIGNAL_ACCOUNT_POST_LAST_LOGOUT.send(sender=session.account, session=session)

        session.at_disconnect(reason)
        SIGNAL_ACCOUNT_POST_LOGOUT.send(sender=session.account, session=session)
        sessid = session.sessid
        # Flush rather than discard: `data_out` defers its AMP send to the next
        # reactor iteration, so anything the caller sent immediately before
        # disconnecting (the `logout` OOB behind `quit`, farewell text) is still
        # sitting in the buffer here. Dropping it loses those frames entirely --
        # the webclient then sees a bare socket close and silently reconnects
        # instead of raising its quit menu. The session is still registered at
        # this point, so the flush finds it.
        if sessid in self._outbuf:
            self._flush_outbuf(sessid)
        if sessid in self and not hasattr(self, "_disconnect_all"):
            del self[sessid]
        if sync_portal:
            # inform portal that session should be closed.
            _send_admin_to_portal(session, operation=amp.SDISCONN, reason=reason)

    def all_sessions_portal_sync(self):
        """
        This is called by the server when it reboots. It syncs all session data
        to the portal. Returns a deferred!

        """
        sessdata = self.get_all_sync_data()
        bus = evennia.EVENNIA_SERVER_SERVICE.portal_bus
        if bus is not None:
            return bus.sync_sessions(sessdata)
        return _send_admin_to_portal(DUMMYSESSION, operation=amp.SSYNC, sessiondata=sessdata)

    def session_portal_sync(self, session):
        """
        This is called by the server when it wants to sync a single session
        with the Portal for whatever reason. Returns a deferred!

        """
        sessdata = {session.sessid: session.get_sync_data()}
        return _send_admin_to_portal(
            DUMMYSESSION, operation=amp.SSYNC, sessiondata=sessdata, clean=False
        )

    def session_portal_partial_sync(self, session_data):
        """
        Call to make a partial update of the session, such as only a particular property.

        Args:
            session_data (dict): Store `{sessid: {property:value}, ...}` defining one or
                more sessions in detail.

        """
        return _send_admin_to_portal(
            DUMMYSESSION, operation=amp.SSYNC, sessiondata=session_data, clean=False
        )

    def disconnect_all_sessions(self, reason="You have been disconnected."):
        """
        Cleanly disconnect all of the connected sessions.

        Args:
            reason (str, optional): The reason for the disconnection.

        """
        # Set flag so self.disconnect() skips individual dict removal; we clear
        # the whole mapping at once below.
        self._disconnect_all = True
        try:
            for session in list(self.values()):
                session.at_disconnect(reason)
        finally:
            del self._disconnect_all
        self.clear()
        # tell portal to disconnect all sessions
        evennia.EVENNIA_SERVER_SERVICE.portal_bus.send_AdminServer2Portal(
            DUMMYSESSION, operation=amp.SDISCONNALL, reason=reason
        )

    def disconnect_duplicate_sessions(
        self, curr_session, reason=_("Logged in from elsewhere. Disconnecting.")
    ):
        """
        Disconnects any existing sessions with the same user.

        args:
            curr_session (Session): Disconnect all Sessions matching this one.
            reason (str, optional): A motivation for disconnecting.

        """
        uid = curr_session.uid
        # we can't compare sessions directly since this will compare addresses and
        # mean connecting from the same host would not catch duplicates
        sid = id(curr_session)
        doublet_sessions = [
            sess for sess in self.values() if sess.logged_in and sess.uid == uid and id(sess) != sid
        ]

        for session in doublet_sessions:
            # A bare close reads as a drop: the resumable shell reconnects and
            # browser-session auto-login re-hits this kick. The logout OOB
            # stops the reconnect; disconnect flushes it before closing.
            session.msg(logout=("logged in from elsewhere",))
            self.disconnect(session, reason)

    def account_count(self):
        """
        Get the number of connected accounts (not sessions since a
        account may have more than one session depending on settings).
        Only logged-in accounts are counted here.

        Returns:
            naccount (int): Number of connected accounts

        """
        return len(set(session.uid for session in self.values() if session.logged_in))

    def all_connected_accounts(self):
        """
        Get a unique list of connected and logged-in Accounts.

        Returns:
            accounts (list): All connected Accounts (which may be fewer than the
                amount of Sessions due to multi-playing).

        """
        return list(
            set(
                session.account
                for session in self.values()
                if session.logged_in and session.account
            )
        )

    def session_from_sessid(self, sessid):
        """
        Get session based on sessid, or None if not found

        Args:
            sessid (int or list): Session id(s).

        Return:
            sessions (Session or list): Session(s) found. This
                is a list if input was a list.

        """
        if is_iter(sessid):
            return [self.get(sid) for sid in sessid if sid in self]
        return self.get(sessid)

    def session_from_account(self, account, sessid):
        """
        Given an account and a session id, return the actual session
        object.

        Args:
            account (Account): The Account to get the Session from.
            sessid (int or list): Session id(s).

        Returns:
            sessions (Session or list): Session(s) found.

        """
        sessions = [
            self[sid]
            for sid in make_iter(sessid)
            if sid in self and self[sid].logged_in and account.uid == self[sid].uid
        ]
        return sessions[0] if len(sessions) == 1 else sessions

    def sessions_from_account(self, account):
        """
        Given an account, return all matching sessions.

        Args:
            account (Account): Account to get sessions from.

        Returns:
            sessions (list): All Sessions associated with this account.

        """
        uid = account.uid
        return [session for session in self.values() if session.logged_in and session.uid == uid]

    def sessions_from_csessid(self, csessid):
        """
        Given a client identification hash (for session types that offer them)
        return all sessions with a matching hash.

        Args
            csessid (str): The session hash.

        Returns:
            sessions (list): The sessions with matching .csessid, if any.

        """
        if not csessid:
            return []
        return [
            session for session in self.values() if session.csessid and session.csessid == csessid
        ]

    def announce_all(self, message):
        """
        Send message to all connected sessions

        Args:
            message (str): Message to send.

        """
        for session in self.values():
            self.data_out(session, text=message)

    def data_out(self, session, **kwargs):
        """
        Sending data Server -> Portal. Messages are buffered per session for
        the current reactor iteration and flushed as a single AMP call.

        Args:
            session (Session): Session to relay to.
            text (str, optional): text data to return

        Notes:
            The outdata will be scrubbed for sending across
            the wire here. Only declared client commands are sent (see
            `evennia.server.protocol.is_client_command`); any other keyword
            is dropped and logged, so server-side data never leaves the
            server.
        """
        undeclared = [key for key in kwargs if not is_client_command(key)]
        if undeclared:
            _log_undeclared(session, undeclared)
            kwargs = {key: value for key, value in kwargs.items() if key not in undeclared}
            if not kwargs.keys() - {"options"}:
                return
        uid = session.sessid
        self._outbuf.setdefault(uid, [])
        self._outbuf[uid].append(kwargs)
        if not self._outbuf_flush_scheduled:
            self._outbuf_flush_scheduled = True
            from evennia.utils import clock

            clock.call_later(0, self._flush_all_outbuf, _task_kind="output")

    def _flush_outbuf(self, uid):
        """Drain one session immediately, such as before disconnect."""
        prepared = self._prepare_outbuf(uid)
        if prepared is None:
            return
        session, frames = prepared
        bus = evennia.EVENNIA_SERVER_SERVICE.portal_bus
        for frame in frames:
            if _watch.WATCHES:
                _watch.tap(session, "out", frame)
            bus.send_MsgServer2Portal(session, **frame)

    def _prepare_outbuf(self, uid, *, clean=True):
        """Pop, coalesce, and clean one session's buffered output.

        Contiguous text messages with matching options are coalesced. Any
        message carrying non-text kwargs (OOB, GMCP,
        prompt, options, etc.) ships as its own frame to preserve the
        pre-batcher one-frame-per-call semantics; merging those last-wins
        silently drops concurrent payloads to the same key.
        """
        msgs = self._outbuf.pop(uid, None)
        if not msgs:
            return None
        session = self.get(uid)
        if session is None:
            return None

        text_parts = []
        text_options = {}
        narrative_parts = []
        narrative_options = None
        frames = []

        def flush_text():
            """Append the current text run before the next distinct frame."""
            joined = "\n".join(p for p in text_parts if p)
            if joined:
                frames.append({"text": (joined, text_options) if text_options else joined})
            text_parts.clear()

        def flush_narrative():
            """Append one merged node frame for a contiguous narrative run."""
            nonlocal narrative_options
            if narrative_parts:
                frames.append(
                    {"narrative": (list(narrative_parts), {}), "options": narrative_options}
                )
                narrative_parts.clear()
            narrative_options = None

        for msg in msgs:
            if any(k != "text" for k in msg):
                if set(msg) <= {"narrative", "options"} and "narrative" in msg:
                    nodes = _narrative_nodes(msg["narrative"])
                    if nodes is not None:
                        options = msg.get("options")
                        if narrative_parts and options != narrative_options:
                            flush_narrative()
                        flush_text()
                        if not narrative_parts:
                            narrative_options = options
                        narrative_parts.extend(nodes)
                        continue
                # mixed or non-text payload: preserve atomically as its own frame
                flush_text()
                flush_narrative()
                text_options = {}
                frames.append(dict(msg))
                continue
            v = msg.get("text")
            options = {}
            if isinstance(v, tuple) and len(v) >= 1:
                if len(v) >= 2 and isinstance(v[1], dict):
                    options = v[1]
                v = v[0]
            if v is not None:
                # A node delivery earlier in the buffer must not be overtaken
                # by text that follows it.
                flush_narrative()
                if options != text_options:
                    flush_text()
                text_options = options
                text_parts.append(str(v))

        flush_text()
        flush_narrative()
        if not clean:
            return session, frames
        clean_started = time.perf_counter()
        cleaned = [self.clean_senddata(session, frame) for frame in frames]
        self._record_clean_duration(clean_started)
        return session, cleaned

    def _shared_clean_key(self, frame):
        """Return a turn-local cache key when base cleaning is session independent."""
        if settings.FUNCPARSER_PARSE_OUTGOING_MESSAGES_ENABLED or _contains_bytes(frame):
            return None
        cleaner = getattr(self.clean_senddata, "__func__", None)
        if cleaner is not SessionHandler.clean_senddata:
            return None
        return _safe_frame_key(frame)

    @staticmethod
    def _record_clean_duration(started):
        """Sample one actual output-cleaning call or batch."""
        from evennia.server.prometheus_metrics import best_effort, record_render_phase

        best_effort("render clean", record_render_phase, "clean", time.perf_counter() - started)

    def _flush_all_outbuf(self):
        """Drain one reactor turn and multicast byte-identical final frames.

        Base cleaning is reused only for byte-free frames while outgoing
        FuncParser evaluation is disabled. Bytes depend on the session's
        encoding, inline functions may inspect the session, and custom cleaner
        overrides have unknown semantics, so those paths remain per session.
        Grouping happens after cleaning, and frame rounds preserve each
        recipient's original message order.
        """
        self._outbuf_flush_scheduled = False
        turn_started = time.perf_counter()
        prepared = []
        for uid in list(self._outbuf):
            try:
                result = self._prepare_outbuf(uid, clean=False)
            except Exception:
                log_trace()
                continue
            if result is not None:
                prepared.append(result)
        if not prepared:
            return
        prepare_seconds = time.perf_counter() - turn_started
        clean_seconds = 0.0
        sends = []

        bus = evennia.EVENNIA_SERVER_SERVICE.portal_bus
        clean_cache = {}
        shareable = len(prepared) > 1
        max_frames = max(len(frames) for _session, frames in prepared)
        for index in range(max_frames):
            groups = {}
            for session, frames in prepared:
                if index >= len(frames):
                    continue
                raw_frame = frames[index]
                cache_key = self._shared_clean_key(raw_frame) if shareable else None
                frame = clean_cache.get(cache_key) if cache_key is not None else None
                if frame is None:
                    clean_started = time.perf_counter()
                    try:
                        frame = self.clean_senddata(session, dict(raw_frame))
                    except Exception:
                        log_trace()
                        continue
                    self._record_clean_duration(clean_started)
                    clean_seconds += time.perf_counter() - clean_started
                    if cache_key is not None:
                        clean_cache[cache_key] = frame
                if _watch.WATCHES:
                    try:
                        _watch.tap(session, "out", frame)
                    except Exception:
                        log_trace()
                if shareable:
                    key = _safe_frame_key(frame)
                else:
                    key = None
                if key is None:
                    # No safe equality key: group this frame alone by identity
                    # so it still ships this turn instead of aborting the rest.
                    key = ("ungrouped", id(frame))
                group = groups.get(key)
                if group is None:
                    groups[key] = (frame, [session])
                else:
                    group[1].append(session)
            for frame, sessions in groups.values():
                send_started = time.perf_counter()
                try:
                    if len(sessions) == 1:
                        bus.send_MsgServer2Portal(sessions[0], **frame)
                    else:
                        bus.send_MsgServer2PortalMany(
                            [session.sessid for session in sessions], **frame
                        )
                except Exception:
                    log_trace()
                sends.append((time.perf_counter() - send_started, frame, len(sessions)))

        total = time.perf_counter() - turn_started
        if total >= _SLOW_OUTBUF_TURN:
            _log_slow_outbuf_turn(total, prepare_seconds, clean_seconds, sends, len(prepared))

    def get_inputfuncs(self):
        """
        Get all registered inputfuncs (access function)

        Returns:
            inputfuncs (dict): A dict of {key:inputfunc,...}
        """
        return _INPUT_FUNCS

    def data_in(self, session, **kwargs):
        """
        We let the data take a "detour" to session.data_in
        so the user can override and see it all in one place.
        That method is responsible to in turn always call
        this class' `sessionhandler.call_inputfunc` with the
        (possibly processed) data.

        """
        if _watch.WATCHES:
            _watch.tap(session, "in", kwargs)
        if session:
            waiting = self._restoring.get(session.sessid)
            if waiting is not None and waiting[0] is session:
                # Its login is not finished, so there is no character to act on yet.
                if len(waiting[1]) < _MAX_HELD_INPUT:
                    waiting[1].append(kwargs)
                return
            session.data_in(**kwargs)

    def call_inputfuncs(self, session, **kwargs):
        """
        Split incoming data into its inputfunc counterparts. This should be
        called by the `serversession.data_in` as
        `sessionhandler.call_inputfunc(self, **kwargs)`.

        We also intercept OOB communication here.

        Args:
            sessions (Session): Session.

        Keyword Args:
            any (tuple): Incoming data from protocol, each
                on the form `commandname=((args), {kwargs})`.

        """

        # distribute incoming data to the correct receiving methods.
        if session:
            input_debug = session.protocol_flags.get("INPUTDEBUG", False)
            for cmdname, (cmdargs, cmdkwargs) in kwargs.items():
                cname = cmdname.strip().lower()
                try:
                    cmdkwargs.pop("options", None)
                    if cname in _INPUT_FUNCS:
                        _INPUT_FUNCS[cname](session, *cmdargs, **cmdkwargs)
                    else:
                        _INPUT_FUNCS["default"](session, cname, *cmdargs, **cmdkwargs)
                except Exception as err:
                    if input_debug:
                        session.msg(err)
                    log_trace()


# These are filled in during server boot.
SESSION_HANDLER = None
SESSIONS = None  # legacy
