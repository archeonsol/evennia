"""
One session's failure during Portal/Server sync stays that session's failure.

The Server bus admits sessions inside the handshake that makes the link ready. A game
hook that raised for one of them failed the whole handshake, the next one replayed the
same session, and no player could reach the game until that socket went away.

Both real buses run here over an in-memory wire, with real handlers and real accounts.
"""

from collections import deque
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import override_settings

import evennia
from evennia.accounts.accounts import DefaultAccount
from evennia.server import ipc_handlers_server, sessionhandler
from evennia.server.bus_result import PublicationResult
from evennia.server.portal import amp, portalsessionhandler
from evennia.server.portal.portalsessionhandler import PortalSessionHandler
from evennia.server.redis_bus import RedisPortalBus, RedisServerBus
from evennia.server.session import Session
from evennia.server.sessionhandler import ServerSessionHandler
from evennia.utils.create import create_account
from evennia.utils.test_resources import EvenniaTestCase


class PortalSocket(Session):
    """A Portal session that records the Server closing it."""

    def at_auth_sync(self):
        pass

    def at_login(self):
        pass

    def disconnect(self, reason=None):
        self.closed = True


@override_settings(MULTISESSION_MODE=2, MODERATION_SESSION_CAPTURE_ENABLED=False)
class SyncFailureTestCase(EvenniaTestCase):
    """A Portal bus and a Server bus joined by a queue instead of Redis."""

    def setUp(self):
        super().setUp()
        self.accounts = {
            sid: create_account(f"sync_account_{sid}", None, "a-long-test-password-9")
            for sid in (1, 2, 3)
        }
        self.server_handler = ServerSessionHandler()
        self.portal_handler = PortalSessionHandler()
        self.portal = SimpleNamespace(server_restart_mode="reload", start_time=1)
        self.service = SimpleNamespace(
            run_initial_setup=Mock(spec=[]),
            run_init_hooks=Mock(spec=[]),
            at_post_portal_sync=Mock(spec=[]),
            get_info_dict=lambda: {},
        )
        self.turns = deque()
        self.wire = deque()
        self.post_logins = []
        self.broken = set()

        def post_login(account, session=None, **kwargs):
            self.post_logins.append(account.id)
            self._fail_if_broken(account)

        for patcher in (
            patch.object(evennia, "SERVER_SESSION_HANDLER", self.server_handler),
            patch.object(evennia, "SESSION_HANDLER", self.server_handler),
            patch.object(evennia, "PORTAL_SESSION_HANDLER", self.portal_handler),
            patch.object(evennia, "EVENNIA_SERVER_SERVICE", self.service),
            patch.object(evennia, "EVENNIA_PORTAL_SERVICE", self.portal),
            patch.object(portalsessionhandler, "_CONNECTION_QUEUE", deque()),
            patch.object(sessionhandler, "delay"),
            patch.object(DefaultAccount, "at_post_login", post_login),
            patch("evennia.utils.clock.call_later", self._call_later),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        trace = patch.object(sessionhandler, "log_trace")
        self.log_trace = trace.start()
        self.addCleanup(trace.stop)

        self.server_bus = RedisServerBus(self.service)
        self.portal_bus = RedisPortalBus(self.portal)
        self.service.portal_bus = self.server_bus
        self.portal.server_amp = self.portal_bus
        self._join(self.server_bus, self.portal_bus)
        self._join(self.portal_bus, self.server_bus)

    def _join(self, bus, peer):
        """Deliver what ``bus`` publishes to ``peer``."""

        def publish(stream, command, data, **kwargs):
            self.wire.append((peer, command, data))
            result = PublicationResult()
            result.succeed()
            return result

        for name, replacement in (("publish", publish), ("fail", lambda reason: None)):
            patcher = patch.object(bus._transport, name, replacement)
            patcher.start()
            self.addCleanup(patcher.stop)
        bus._transport.online = True

    def _call_later(self, seconds, fn, *args, **kwargs):
        kwargs.pop("_task_kind", None)
        self.turns.append((fn, args, kwargs))

    def _fail_if_broken(self, account):
        if account.id in {self.accounts[sid].id for sid in self.broken}:
            raise ValueError("Model instances passed to related filters must be saved.")

    def socket(self, sid, *, authenticated=True, confirmed=False):
        """Add a socket to the Portal, logged in to account ``sid`` unless told not to."""
        session = PortalSocket()
        session.init_session("telnet", "127.0.0.1", self.portal_handler)
        session.sessid = sid
        session.server_connected = False
        session.closed = False
        if authenticated:
            session.uid = self.accounts[sid].id
            session.uname = self.accounts[sid].username
            session.logged_in = True
        self.portal_handler._ensure_bus_socket(session)
        session._bus_confirmed = confirmed
        self.portal_handler[sid] = session
        return session

    def pump(self):
        """Run the wire and the loop until both are quiet."""
        for _ in range(500):
            if self.wire:
                peer, command, data = self.wire.popleft()
                peer._receive_frame(command, data)
            elif self.turns:
                fn, args, kwargs = self.turns.popleft()
                fn(*args, **kwargs)
            else:
                return
        self.fail("the buses never went quiet")

    def synchronize(self):
        """Run one handshake from the Portal's probe."""
        for bus in (self.server_bus, self.portal_bus):
            bus._transport.online = True
        self.portal_bus._handshake.tick()
        self.pump()

    def resynchronize(self):
        """Lose the generation and negotiate a new one."""
        self.server_bus._handshake.disconnect()
        self.portal_bus._handshake.disconnect()
        self.wire.clear()
        self.synchronize()

    def assertLinkReady(self):
        self.assertIsNone(self.server_bus.last_sync_error)
        self.assertTrue(self.server_bus.ready, "the Server bus is not ready")
        self.assertTrue(self.portal_bus.ready, "the Portal bus is not ready")

    def assertLoggedIn(self, *sids):
        for sid in sids:
            session = self.server_handler[sid]
            self.assertTrue(session.logged_in, sid)
            self.assertEqual(session.account.id, self.accounts[sid].id)
            self.assertIn(self.accounts[sid].id, self.post_logins)
            self.assertFalse(self.portal_handler[sid].closed, sid)

    def assertDropped(self, sid, socket):
        self.assertNotIn(sid, self.server_handler)
        self.assertNotIn(sid, self.server_handler._restoring)
        self.assertFalse(self.accounts[sid].is_connected)
        self.assertNotIn(sid, self.portal_handler)
        self.assertTrue(socket.closed)

    def assertTraceLogged(self, sid):
        messages = [call.args[0] for call in self.log_trace.call_args_list]
        self.assertTrue(
            any(message.startswith(f"session {sid}:") for message in messages), messages
        )


class TestSingleSessionPath(SyncFailureTestCase):
    """Exactly one authenticated socket arrives, so its login runs inside the sync."""

    def test_the_link_becomes_ready_and_the_other_sockets_are_served(self):
        self.broken = {1}
        broken = self.socket(1)
        self.socket(2, authenticated=False)

        self.synchronize()

        self.assertLinkReady()
        self.assertDropped(1, broken)
        self.assertIn(2, self.server_handler)
        self.assertFalse(self.portal_handler[2].closed)
        self.assertTraceLogged(1)

    def test_the_failed_socket_is_not_replayed_by_the_next_sync(self):
        self.broken = {1}
        self.socket(1)
        self.synchronize()

        self.resynchronize()

        self.assertLinkReady()
        self.assertEqual(self.post_logins, [self.accounts[1].id])

    def test_a_new_connection_that_fails_leaves_the_ready_link_and_its_players(self):
        self.socket(2)
        self.synchronize()
        self.broken = {1}
        broken = self.socket(1)

        ipc_handlers_server.receive_adminportal2server(
            amp.dumps_admin((1, {"operation": amp.PCONN, "sessiondata": broken.get_sync_data()}))
        )
        self.pump()

        self.assertLinkReady()
        self.assertDropped(1, broken)
        self.assertLoggedIn(2)
        self.assertTraceLogged(1)

    def test_a_logout_that_fails_too_still_removes_the_session(self):
        self.broken = {1}
        broken = self.socket(1)
        self.socket(2, authenticated=False)

        def at_disconnect(account, reason=None, **kwargs):
            self._fail_if_broken(account)

        with patch.object(DefaultAccount, "at_disconnect", at_disconnect):
            self.synchronize()

        self.assertLinkReady()
        self.assertDropped(1, broken)
        self.assertTraceLogged(1)


class TestManySessionPath(SyncFailureTestCase):
    """Several authenticated sockets arrive, so each second half gets its own turn."""

    def sockets(self):
        return {sid: self.socket(sid) for sid in (1, 2, 3)}

    def assertOnlyFirstDropped(self, sockets):
        self.assertLinkReady()
        self.assertDropped(1, sockets[1])
        self.assertLoggedIn(2, 3)
        self.assertTraceLogged(1)

    def test_a_failing_post_login_drops_only_that_session(self):
        self.broken = {1}
        sockets = self.sockets()

        self.synchronize()

        self.assertOnlyFirstDropped(sockets)

    def synchronize_with_raising_hook(self, hook):
        """Make a hook of the first half of a login raise for the broken account."""
        self.broken = {1}
        sockets = self.sockets()

        def raising(account, *args, **kwargs):
            self._fail_if_broken(account)

        with patch.object(DefaultAccount, hook, raising):
            self.synchronize()

        self.assertOnlyFirstDropped(sockets)
        self.assertNotIn(self.accounts[1].id, self.post_logins)

    def test_a_failing_post_load_drops_only_that_session(self):
        self.synchronize_with_raising_hook("at_post_load")

    def test_a_failing_pre_login_drops_only_that_session(self):
        self.synchronize_with_raising_hook("at_pre_login")

    def test_a_failing_post_login_and_logout_drop_only_that_session(self):
        self.broken = {1}
        sockets = self.sockets()

        def at_disconnect(account, reason=None, **kwargs):
            self._fail_if_broken(account)

        with patch.object(DefaultAccount, "at_disconnect", at_disconnect):
            self.synchronize()

        self.assertOnlyFirstDropped(sockets)


class TestRestoreAtServerStart(SyncFailureTestCase):
    """A starting Server rebuilds confirmed sessions without logging them in again."""

    def test_a_session_that_cannot_be_restored_does_not_stop_startup(self):
        self.broken = {1}
        sockets = {sid: self.socket(sid, confirmed=True) for sid in (1, 2, 3)}
        restored = []

        def restore(account, session):
            self._fail_if_broken(account)
            restored.append(account.id)

        with patch.object(DefaultAccount, "at_sync_restore_puppet", restore):
            self.synchronize()

        self.assertLinkReady()
        self.assertDropped(1, sockets[1])
        self.assertEqual(restored, [self.accounts[2].id, self.accounts[3].id])
        for sid in (2, 3):
            self.assertTrue(self.server_handler[sid].logged_in)
            self.assertFalse(sockets[sid].closed)
        self.service.at_post_portal_sync.assert_called_once_with("reload")
        self.assertTraceLogged(1)


class TestDisconnectDuringSync(SyncFailureTestCase):
    """The sync also ends sessions whose sockets are gone."""

    def test_a_logout_hook_that_raises_does_not_stop_the_sync(self):
        for sid in (1, 2):
            self.socket(sid)
        self.synchronize()
        self.broken = {1}
        del self.portal_handler[1]

        def at_disconnect(account, reason=None, **kwargs):
            self._fail_if_broken(account)

        with patch.object(DefaultAccount, "at_disconnect", at_disconnect):
            self.resynchronize()

        self.assertLinkReady()
        self.assertNotIn(1, self.server_handler)
        self.assertFalse(self.accounts[1].is_connected)
        self.assertLoggedIn(2)
        self.assertTraceLogged(1)
