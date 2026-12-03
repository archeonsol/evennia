try:
    from django.utils.unittest import TestCase
except ImportError:
    from django.test import TestCase

try:
    from django.utils import unittest
except ImportError:
    import unittest

import json
import string
import sys

import mock
from django.test import override_settings
from mock import MagicMock, Mock
from twisted.conch.telnet import DO, DONT, IAC, NAWS, SB, SE, WILL
from twisted.internet.base import DelayedCall
from twisted.test import proto_helpers
from twisted.trial.unittest import TestCase as TwistedTestCase

import evennia
from evennia.server.portal import irc, portalsessionhandler
from evennia.server.portal.portalsessionhandler import PortalSessionHandler
from evennia.server.portal.service import EvenniaPortalService
from evennia.server.portal.ws_protocol import WSServerFactory
from evennia.utils.test_resources import BaseEvenniaTest

from .amp import AMP_MAXLEN, AMPMultiConnectionProtocol, MsgPortal2Server, MsgServer2Portal
from .amp_server import AMPServerFactory
from .charset import ACCEPTED as CHARSET_ACCEPTED
from .charset import CHARSET
from .charset import REJECTED as CHARSET_REJECTED
from .charset import REQUEST as CHARSET_REQUEST
from .mccp import MCCP
from .mssp import MSSP
from .mxp import MXP
from .naws import DEFAULT_HEIGHT, DEFAULT_WIDTH
from .suppress_ga import SUPPRESS_GA
from .telnet import TelnetProtocol, TelnetServerFactory
from .telnet_oob import GMCP, MSDP, MSDP_VAL, MSDP_VAR
from .ttype import IS, TTYPE
from .webclient import WebSocketClient


class TestAMPServer(TwistedTestCase):
    """
    Test AMP communication
    """

    def setUp(self):
        super().setUp()
        portal = Mock()
        factory = AMPServerFactory(portal)
        self.proto = factory.buildProtocol(("localhost", 0))
        self.transport = MagicMock()  # proto_helpers.StringTransport()
        self.transport.client = ["localhost"]
        self.transport.write = MagicMock()

    def test_amp_out(self):
        # MsgServer2Portal uses the session-serde JSON envelope (see
        # amp.dumps_session / amp_serde.pack_session_message), not pickle.
        # Asserting exact wire bytes would be both pickle-version fragile and
        # wrong for the JSON path; instead verify the transport got the AMP
        # frame for the right command and that dumps_session round-trips the
        # payload through loads_session.
        from evennia.server.portal import amp

        self.proto.makeConnection(self.transport)
        self.proto.data_to_server(MsgServer2Portal, 1, test=2)

        self.assertTrue(self.transport.write.called)
        wire = self.transport.write.call_args[0][0]
        self.assertIn(b"MsgServer2Portal", wire)
        self.assertIn(b"packed_data", wire)

        packed = amp.dumps_session((1, {"test": 2}))
        sessid, kwargs = amp.loads_session(packed)
        self.assertEqual(sessid, 1)
        self.assertEqual(kwargs, {"test": 2})

        with mock.patch("evennia.server.portal.amp.amp.AMP.dataReceived") as mocked_amprecv:
            self.proto.dataReceived(wire)
            mocked_amprecv.assert_called_with(wire)

    def test_amp_in(self):
        # MsgPortal2Server uses the session-serde JSON envelope (see
        # amp.dumps_session / amp_serde.pack_session_message), not pickle.
        # Asserting the exact wire bytes would be both pickle-version
        # fragile and wrong for the JSON path; instead verify that the
        # transport got the AMP frame for the right command and that
        # dumps_session round-trips the payload through loads_session.
        from evennia.server.portal import amp

        self.proto.makeConnection(self.transport)
        self.proto.data_to_server(MsgPortal2Server, 1, test=2)

        self.assertTrue(self.transport.write.called)
        wire = self.transport.write.call_args[0][0]
        self.assertIn(b"MsgPortal2Server", wire)
        self.assertIn(b"packed_data", wire)

        packed = amp.dumps_session((1, {"test": 2}))
        sessid, kwargs = amp.loads_session(packed)
        self.assertEqual(sessid, 1)
        self.assertEqual(kwargs, {"test": 2})

        with mock.patch("evennia.server.portal.amp.amp.AMP.dataReceived") as mocked_amprecv:
            self.proto.dataReceived(wire)
            mocked_amprecv.assert_called_with(wire)

    def test_large_msg(self):
        """
        Send a message whose payload exceeds AMP_MAXLEN. The serde packs our own
        trusted data without a string-length cap, and AMP's Compressed argument
        splits the oversized value across continuation frames (``packed_data``,
        ``packed_data.2``, ...) on the wire.
        """
        self.proto.makeConnection(self.transport)
        outstr = "test" * AMP_MAXLEN
        self.proto.data_to_server(MsgServer2Portal, 1, test=outstr)

        self.assertTrue(self.transport.write.called)
        wire = b"".join(call.args[0] for call in self.transport.write.call_args_list)
        self.assertIn(b"MsgServer2Portal", wire)
        # the oversized value forced AMP to emit at least one continuation frame
        self.assertIn(b"packed_data.2", wire)

        # the serde itself round-trips an oversized outbound payload on pack
        from evennia.server.portal import amp

        packed = amp.dumps_session((1, {"test": outstr}))
        self.assertTrue(packed.startswith(b"J1"))


class TestIRC(TestCase):
    def test_plain_ansi(self):
        """
        Test that printable characters do not get mangled.
        """
        irc_ansi = irc.parse_ansi_to_irc(string.printable)
        ansi_irc = irc.parse_irc_to_ansi(string.printable)
        self.assertEqual(irc_ansi, string.printable)
        self.assertEqual(ansi_irc, string.printable)

    def test_bold(self):
        s_irc = "\x02thisisatest"
        s_eve = r"|hthisisatest"
        self.assertEqual(irc.parse_ansi_to_irc(s_eve), s_irc)
        self.assertEqual(s_eve, irc.parse_irc_to_ansi(s_irc))

    def test_italic(self):
        s_irc = "\x02thisisatest"
        s_eve = r"|hthisisatest"
        self.assertEqual(irc.parse_ansi_to_irc(s_eve), s_irc)

    def test_colors(self):
        color_map = (
            ("\0030", r"|w"),
            ("\0031", r"|X"),
            ("\0032", r"|B"),
            ("\0033", r"|G"),
            ("\0034", r"|r"),
            ("\0035", r"|R"),
            ("\0036", r"|M"),
            ("\0037", r"|Y"),
            ("\0038", r"|y"),
            ("\0039", r"|g"),
            ("\00310", r"|C"),
            ("\00311", r"|c"),
            ("\00312", r"|b"),
            ("\00313", r"|m"),
            ("\00314", r"|x"),
            ("\00315", r"|W"),
            ("\00399,5", r"|[r"),
            ("\00399,3", r"|[g"),
            ("\00399,7", r"|[y"),
            ("\00399,2", r"|[b"),
            ("\00399,6", r"|[m"),
            ("\00399,10", r"|[c"),
            ("\00399,15", r"|[w"),
            ("\00399,1", r"|[x"),
        )

        for m in color_map:
            self.assertEqual(irc.parse_irc_to_ansi(m[0]), m[1])
            self.assertEqual(m[0], irc.parse_ansi_to_irc(m[1]))

    def test_identity(self):
        """
        Test that the composition of the function and
        its inverse gives the correct string.
        """

        s = r"|wthis|Xis|gis|Ma|C|complex|*string"

        self.assertEqual(irc.parse_irc_to_ansi(irc.parse_ansi_to_irc(s)), s)


class TestTelnet(TwistedTestCase):
    def setUp(self):
        super().setUp()
        # connectionMade schedules the telnet handshake via delay(); without a
        # bound loop _DeferLaterCompat.call_later has nowhere to schedule and
        # raises. Bind a fresh, non-running loop (mirroring the old always-present
        # reactor): the handshake is scheduled but never fires, and each test
        # cancels it. Restore the prior global loop identity on teardown.
        import asyncio

        from evennia.utils import clock

        self._saved_loop = (clock._main_loop, clock._loop_thread_id)
        self._loop = asyncio.new_event_loop()
        clock.bind_loop(self._loop)

        def _restore():
            self._loop.close()
            clock._main_loop, clock._loop_thread_id = self._saved_loop

        self.addCleanup(_restore)
        self.portal = EvenniaPortalService()
        evennia.EVENNIA_PORTAL_SERVICE = self.portal
        self.amp_server_factory = AMPServerFactory(self.portal)
        self.amp_server = self.amp_server_factory.buildProtocol("127.0.0.1")
        factory = TelnetServerFactory()
        factory.protocol = TelnetProtocol
        evennia.PORTAL_SESSION_HANDLER = PortalSessionHandler()
        factory.sessionhandler = evennia.PORTAL_SESSION_HANDLER
        factory.sessionhandler.portal = Mock()
        self.proto = factory.buildProtocol(("localhost", 0))
        self.transport = proto_helpers.StringTransport()
        self.addCleanup(factory.sessionhandler.disconnect_all)

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_command_stacking_no_type_error(self):
        self.transport.client = ["localhost"]
        self.transport.setTcpKeepAlive = Mock()
        d = self.proto.makeConnection(self.transport)
        # Mudlet sends multiple commands in one packet when command stacking
        data = b"wave\r\nsay hi\r\n"
        try:
            self.proto.dataReceived(data)
        except TypeError:
            self.fail("dataReceived raised TypeError on stacked commands")
        # clean up to prevent Unclean reactor
        self.proto.nop_keep_alive.stop()
        self.proto._handshake_delay.cancel()
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_line_relayed_with_single_trailing_newline(self):
        """Portal contract: each completed wire line reaches the server
        exactly once, with the CR/LF terminator normalized to one newline. The
        server-side inputfunc strips it before the command parser sees it."""
        self.transport.client = ["localhost"]
        self.transport.setTcpKeepAlive = Mock()
        d = self.proto.makeConnection(self.transport)
        self.proto.data_in = Mock()
        self.proto.dataReceived(b"up\r\n")
        self.proto.data_in.assert_called_once_with(text=b"up\n")
        self.proto.nop_keep_alive.stop()
        self.proto._handshake_delay.cancel()
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_mudlet_ttype(self):
        self.transport.client = ["localhost"]
        self.transport.setTcpKeepAlive = Mock()
        d = self.proto.makeConnection(self.transport)
        # test suppress_ga
        self.assertTrue(self.proto.protocol_flags["NOGOAHEAD"])
        self.proto.dataReceived(IAC + DONT + SUPPRESS_GA)
        self.assertFalse(self.proto.protocol_flags["NOGOAHEAD"])
        self.assertEqual(self.proto.handshakes, 8)
        # test naws
        self.assertEqual(self.proto.protocol_flags["SCREENWIDTH"], {0: DEFAULT_WIDTH})
        self.assertEqual(self.proto.protocol_flags["SCREENHEIGHT"], {0: DEFAULT_HEIGHT})
        self.proto.dataReceived(IAC + WILL + NAWS)
        self.proto.dataReceived(b"".join([IAC, SB, NAWS, b"", b"x", b"", b"d", IAC, SE]))
        self.assertEqual(self.proto.protocol_flags["SCREENWIDTH"][0], 78)
        self.assertEqual(self.proto.protocol_flags["SCREENHEIGHT"][0], 45)
        self.assertEqual(self.proto.handshakes, 7)
        # test ttype
        self.assertFalse(self.proto.protocol_flags["TTYPE"])
        self.assertTrue(self.proto.protocol_flags["ANSI"])
        self.proto.dataReceived(IAC + WILL + TTYPE)
        self.proto.dataReceived(b"".join([IAC, SB, TTYPE, IS, b"MUDLET", IAC, SE]))
        self.assertTrue(self.proto.protocol_flags["XTERM256"])
        self.assertEqual(self.proto.protocol_flags["CLIENTNAME"], "MUDLET")
        self.assertTrue(self.proto.protocol_flags["FORCEDENDLINE"])
        self.assertTrue(self.proto.protocol_flags["NOGOAHEAD"])
        self.assertFalse(self.proto.protocol_flags["NOPROMPTGOAHEAD"])
        self.proto.dataReceived(b"".join([IAC, SB, TTYPE, IS, b"XTERM", IAC, SE]))
        self.proto.dataReceived(b"".join([IAC, SB, TTYPE, IS, b"MTTS 137", IAC, SE]))
        self.assertEqual(self.proto.handshakes, 6)
        # test mccp
        self.proto.dataReceived(IAC + DONT + MCCP)
        self.assertFalse(self.proto.protocol_flags["MCCP"])
        self.assertEqual(self.proto.handshakes, 5)
        # test mssp
        self.proto.dataReceived(IAC + DONT + MSSP)
        self.assertEqual(self.proto.handshakes, 4)
        # test oob
        self.proto.dataReceived(IAC + DO + MSDP)
        self.proto.dataReceived(
            b"".join([IAC, SB, MSDP, MSDP_VAR, b"LIST", MSDP_VAL, b"COMMANDS", IAC, SE])
        )
        self.assertTrue(self.proto.protocol_flags["OOB"])
        self.assertEqual(self.proto.handshakes, 3)
        # test mxp
        self.proto.dataReceived(IAC + DONT + MXP)
        self.assertFalse(self.proto.protocol_flags["MXP"])
        self.assertEqual(self.proto.handshakes, 2)
        # clean up to prevent Unclean reactor
        self.proto.nop_keep_alive.stop()
        self.proto._handshake_delay.cancel()
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_subneg_framing_preserves_payload_bytes(self):
        """Subnegotiation frames are binary: line-ending rewriting must not
        touch the payload and an IAC byte inside it must be doubled, or the
        frame terminator is eaten and the client desynchronizes until the next
        subnegotiation."""
        self.transport.client = ["localhost"]
        self.transport.setTcpKeepAlive = Mock()
        d = self.proto.makeConnection(self.transport)
        self.transport.clear()
        self.proto._write_subneg(GMCP, b"Char.Vitals\nhp\xffmax")
        self.assertEqual(
            self.transport.value(),
            IAC + SB + GMCP + b"Char.Vitals\nhp" + IAC + IAC + b"max" + IAC + SE,
        )
        self.proto.nop_keep_alive.stop()
        self.proto._handshake_delay.cancel()
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_oob_data_out_frames_as_subneg(self):
        """OOB output ships as proper IAC SB ... IAC SE subnegotiations."""
        self.transport.client = ["localhost"]
        self.transport.setTcpKeepAlive = Mock()
        d = self.proto.makeConnection(self.transport)
        self.proto.oob.GMCP = True
        self.transport.clear()
        self.proto.oob.data_out("char_vitals", hp=1)
        frame = self.transport.value()
        self.assertTrue(frame.startswith(IAC + SB + GMCP + b"Char.Vitals "))
        self.assertTrue(frame.endswith(IAC + SE))
        self.proto.nop_keep_alive.stop()
        self.proto._handshake_delay.cancel()
        return d

    def test_mxp_parse(self):
        """
        Test that mxp_parse correctly converts Evennia MXP markup to MXP escape sequences,
        and leaves messages without MXP markup untouched.
        """
        from evennia.server.portal.mxp import MXP_TEMPSECURE, mxp_parse

        # no MXP markup - should be returned unchanged
        self.assertEqual(mxp_parse("hello world"), "hello world")

        # angle brackets without MXP markup - should be returned unchanged
        self.assertEqual(mxp_parse("<name>"), "<name>")

        # basic link substitution
        result = mxp_parse("|lchelp overview|lthelp overview|le")
        self.assertIn('<SEND HREF="help overview">', result)
        self.assertIn("help overview", result)
        self.assertIn(MXP_TEMPSECURE, result)
        self.assertNotIn("|lc", result)
        self.assertNotIn("|lt", result)
        self.assertNotIn("|le", result)

        # surrounding text should pass through unchanged
        result = mxp_parse("<|lchelp eat|lthelp eat|le>")
        self.assertIn("<", result)
        self.assertIn(">", result)
        self.assertNotIn("&lt;", result)
        self.assertNotIn("&gt;", result)
        self.assertIn('<SEND HREF="help eat">', result)

        # non-MXP ampersands should pass through unchanged
        result = mxp_parse("fish & chips |lchelp eat|lthelp eat|le")
        self.assertIn("fish & chips", result)
        self.assertNotIn("&amp;", result)

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_naws_resize_syncs_updated_width(self):
        """
        Verify that a NAWS resize packet causes sessionhandler.sync to be called
        AFTER negotiate_sizes has updated SCREENWIDTH, not before.
        Regression test for the ordering bug introduced in #3498.
        """

        self.transport.client = ["localhost"]
        self.transport.setTcpKeepAlive = Mock()
        d = self.proto.makeConnection(self.transport)
        self.addCleanup(self.proto.nop_keep_alive.stop)
        self.addCleanup(self.proto._handshake_delay.cancel)

        # Complete NAWS handshake: client says WILL NAWS -> sets AUTORESIZE=True
        self.proto.dataReceived(IAC + WILL + NAWS)
        self.assertTrue(self.proto.protocol_flags["AUTORESIZE"])

        # Patch sync before any NAWS subneg so it never tries sessionhandler.get()
        # (the session isn't reachable via get() in this test setup). Capture
        # SCREENWIDTH at the moment sync is called to assert ordering.
        synced_widths = []

        def capturing_sync(session):
            synced_widths.append(self.proto.protocol_flags["SCREENWIDTH"][0])

        self.proto.sessionhandler.sync = capturing_sync

        # Initial size from handshake (120 wide, 40 tall)
        self.proto.dataReceived(b"".join([IAC, SB, NAWS, b"\x00\x78", b"\x00\x28", IAC, SE]))
        self.assertEqual(self.proto.protocol_flags["SCREENWIDTH"][0], 120)

        synced_widths.clear()

        # Simulate a terminal resize to 160 wide, 50 tall
        self.proto.dataReceived(b"".join([IAC, SB, NAWS, b"\x00\xa0", b"\x00\x32", IAC, SE]))

        # SCREENWIDTH must be updated to 160 BEFORE sync fires
        self.assertEqual(self.proto.protocol_flags["SCREENWIDTH"][0], 160)
        self.assertEqual(synced_widths, [160])  # sync saw the NEW width, not 120

        return d

    # -- CHARSET (RFC 2066) and the ASCII fallback --------------------------
    #
    # Game text is Unicode (box-drawing frames, bars, arrows). A telnet client
    # left in ASCII or Latin-1 mode showed each multi-byte character as
    # replacement diamonds. The portal now offers UTF-8 through CHARSET, and a
    # session that never confirms UTF-8 gets text folded to what it can show.

    def _connect(self):
        self.transport.client = ["localhost"]
        self.transport.setTcpKeepAlive = Mock()
        d = self.proto.makeConnection(self.transport)
        self.addCleanup(self.proto.nop_keep_alive.stop)
        self.addCleanup(self.proto._handshake_delay.cancel)
        self.synced = []
        self.proto.sessionhandler.sync = lambda session: self.synced.append(
            dict(session.protocol_flags)
        )
        return d

    def _sb(self, *parts):
        return b"".join([IAC, SB, CHARSET, *parts, IAC, SE])

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_charset_offers_utf8_and_takes_the_answer(self):
        d = self._connect()
        self.assertIn(IAC + WILL + CHARSET, self.transport.value())
        self.assertFalse(self.proto.protocol_flags.get("UTF-8"))
        before = self.proto.handshakes
        self.proto.dataReceived(IAC + DO + CHARSET)
        self.assertIn(self._sb(CHARSET_REQUEST, b";UTF-8"), self.transport.value())
        self.proto.dataReceived(self._sb(CHARSET_ACCEPTED, b"UTF-8"))
        self.assertIs(self.proto.protocol_flags["UTF-8"], True)
        self.assertEqual(self.proto.protocol_flags["ENCODING"], "utf-8")
        self.assertEqual(self.proto.handshakes, before - 1)
        self.assertIn("CHARSET", self.proto.protocol_flags["NEG_ORDER"])
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_charset_refused_leaves_utf8_unconfirmed(self):
        d = self._connect()
        before = self.proto.handshakes
        self.proto.dataReceived(IAC + DONT + CHARSET)
        self.assertEqual(self.proto.handshakes, before - 1)
        self.assertFalse(self.proto.protocol_flags.get("UTF-8"))
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_charset_rejected(self):
        d = self._connect()
        before = self.proto.handshakes
        self.proto.dataReceived(IAC + DO + CHARSET)
        self.proto.dataReceived(self._sb(CHARSET_REJECTED))
        self.assertEqual(self.proto.handshakes, before - 1)
        self.assertFalse(self.proto.protocol_flags.get("UTF-8"))
        # A repeated answer does not count the handshake twice.
        self.proto.dataReceived(self._sb(CHARSET_REJECTED))
        self.assertEqual(self.proto.handshakes, before - 1)
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_charset_request_from_the_client(self):
        d = self._connect()
        self.proto.dataReceived(IAC + WILL + CHARSET)
        self.assertIn(IAC + DO + CHARSET, self.transport.value())
        self.proto.dataReceived(self._sb(CHARSET_REQUEST, b" ISO-8859-1 utf-8"))
        self.assertIn(self._sb(CHARSET_ACCEPTED, b"utf-8"), self.transport.value())
        self.assertIs(self.proto.protocol_flags["UTF-8"], True)
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_charset_request_without_utf8_is_rejected(self):
        d = self._connect()
        self.proto.dataReceived(IAC + WILL + CHARSET)
        self.proto.dataReceived(self._sb(CHARSET_REQUEST, b";ISO-8859-1;CP437"))
        self.assertIn(self._sb(CHARSET_REJECTED), self.transport.value())
        self.assertFalse(self.proto.protocol_flags.get("UTF-8"))
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_charset_accepted_after_the_handshake_reaches_the_server(self):
        # A slow client answers after the handshake timeout already synced the
        # session; the server must still learn it is UTF-8.
        d = self._connect()
        self.proto.handshake_done(timeout=True)
        self.synced.clear()
        self.proto.dataReceived(IAC + DO + CHARSET)
        self.proto.dataReceived(self._sb(CHARSET_ACCEPTED, b"UTF-8"))
        self.assertTrue(self.synced and self.synced[-1].get("UTF-8"))
        return d

    def _sent(self, text, **options):
        self.transport.clear()
        self.proto.send_text(text, options=options)
        return self.transport.value()

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_unconfirmed_client_gets_folded_text(self):
        d = self._connect()
        sent = self._sent("┌─┐ café → │")
        self.assertIn(b"+-+ cafe > |", sent)
        self.assertNotIn("─".encode("utf-8"), sent)
        # Prompts are folded too.
        self.transport.clear()
        self.proto.send_prompt("HP ■■□ >", options={})
        self.assertIn(b"HP ##. >", self.transport.value())
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_utf8_client_gets_unicode(self):
        d = self._connect()
        self.proto.protocol_flags["UTF-8"] = True
        self.assertIn("┌─┐ café".encode("utf-8"), self._sent("┌─┐ café"))
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_fallback_can_be_turned_off(self):
        d = self._connect()
        with override_settings(TELNET_ASCII_FALLBACK=False):
            self.assertIn("┌─┐".encode("utf-8"), self._sent("┌─┐"))
        return d

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_legacy_encoding_keeps_what_it_can_carry(self):
        d = self._connect()
        self.proto.protocol_flags["ENCODING"] = "cp437"
        self.assertIn("┌─┐ café >".encode("cp437"), self._sent("┌─┐ café →"))
        return d


class TestWebSocket(BaseEvenniaTest):
    def setUp(self):
        super().setUp()
        self.portal = EvenniaPortalService()
        evennia.EVENNIA_PORTAL_SERVICE = self.portal
        self.amp_server_factory = AMPServerFactory(self.portal)
        self.amp_server = self.amp_server_factory.buildProtocol("127.0.0.1")
        self.proto = WebSocketClient()
        self.proto.factory = WSServerFactory()
        evennia.PORTAL_SESSION_HANDLER = PortalSessionHandler()
        self.proto.factory.sessionhandler = evennia.PORTAL_SESSION_HANDLER
        self.proto.sessionhandler = evennia.PORTAL_SESSION_HANDLER
        self.proto.sessionhandler.portal = Mock()
        self.proto.transport = proto_helpers.StringTransport()
        # self.proto.transport = proto_helpers.FakeDatagramTransport()
        self.proto.transport.client = ["localhost"]
        self.proto.transport.setTcpKeepAlive = Mock()
        self.proto.state = MagicMock()
        self.addCleanup(self.proto.factory.sessionhandler.disconnect_all)
        DelayedCall.debug = True

    def tearDown(self):
        super().tearDown()

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_data_in(self):
        self.proto.sessionhandler.data_in = MagicMock()
        self.proto.onOpen()
        msg = json.dumps(["logged_in", (), {}]).encode()
        self.proto.onMessage(msg, isBinary=False)
        self.proto.sessionhandler.data_in.assert_called_with(self.proto, logged_in=[[], {}])
        sendStr = "You can get anything you want at Alice's Restaurant."
        msg = json.dumps(["text", (sendStr,), {}]).encode()
        self.proto.onMessage(msg, isBinary=False)
        self.proto.sessionhandler.data_in.assert_called_with(self.proto, text=[[sendStr], {}])

    @mock.patch.object(portalsessionhandler, "clock", new=MagicMock())
    def test_data_out(self):
        self.proto.onOpen()
        self.proto.sendEncoded = MagicMock()
        self.proto.sessionhandler.data_out(self.proto, text=[["Excepting Alice"], {}])
        self.proto.sendEncoded.assert_called_once()
        call_args = self.proto.sendEncoded.call_args
        data = call_args[0][0]
        # EvenniaV1Format encodes as JSON TEXT frame
        parsed = json.loads(data)
        self.assertEqual(parsed[0], "text")
        self.assertEqual(parsed[1], ["Excepting Alice"])
        # Verify frame is sent as TEXT (not BINARY) — v1 uses JSON TEXT frames
        args, kwargs = call_args
        is_binary = kwargs.get("is_binary", args[1] if len(args) > 1 else False)
        self.assertFalse(is_binary)


class TestServerWatchdog(TestCase):
    """Portal dead-server watchdog (``_maybe_restart_dead_server``)."""

    def _armed_portal(self):
        """A Portal in the armed state: a Server was up and its restart mode cleared."""
        portal = EvenniaPortalService()
        portal.server_restart_mode = None
        portal.server_process_id = 4242
        portal.server_twistd_cmd = ["python", "server.py"]
        portal._launcher_amp_protocol = MagicMock()
        portal._last_server_autorestart = 0.0
        return portal

    @mock.patch("evennia.server.portal.service.logger")
    @mock.patch("evennia.server.portal.service.time")
    @mock.patch("evennia.server.redis_bus._pid_alive", return_value=False)
    def test_failed_restart_does_not_permanently_disarm(self, _alive, mock_time, _logger):
        portal = self._armed_portal()

        # first tick sees the Server dead and fires a restart
        mock_time.monotonic.return_value = 1000.0
        portal._maybe_restart_dead_server()
        self.assertEqual(portal._launcher_amp_protocol.start_server.call_count, 1)

        # the relaunched Server never comes up (no PSYNC → no new pid reported).
        # once past the 30s throttle a later tick must try again, not stay disarmed.
        mock_time.monotonic.return_value = 1031.0
        portal._maybe_restart_dead_server()
        self.assertEqual(portal._launcher_amp_protocol.start_server.call_count, 2)


class TestDiscordHeartbeatCancel(TestCase):
    """Discord heartbeat timer cancel (``_cancel_heartbeat``)."""

    def test_cancel_heartbeat_cancels_asyncio_timerhandle(self):
        import asyncio

        from evennia.server.portal.discord import DiscordClient

        loop = asyncio.new_event_loop()
        try:
            fired = []
            handle = loop.call_later(1000, lambda: fired.append(True))
            client = object.__new__(DiscordClient)
            client.nextHeartbeatCall = handle

            client._cancel_heartbeat()

            # the underlying asyncio timer must actually be cancelled, not just
            # the local ref dropped, or a stale heartbeat keeps firing
            self.assertTrue(handle.cancelled())
            self.assertIsNone(client.nextHeartbeatCall)
        finally:
            loop.close()


class TestDiscordThreadRetry(TestCase):
    """Forum-thread create retry must not lose the popped ``forum`` kwarg."""

    def test_retry_preserves_forum_kwarg(self):
        from evennia.server.portal import discord

        client = object.__new__(discord.DiscordClient)
        client.sessionhandler = MagicMock()
        captured = {}

        class _Req:
            def addCallback(self, cb):
                captured["cb"] = cb
                return self

        with (
            mock.patch.object(discord.http, "request", return_value=_Req()),
            mock.patch.object(discord, "delay") as mock_delay,
        ):
            client.send_create_thread("MyThread", "123", "job7", forum=True, applied_tags=["9"])
            resp = MagicMock()
            resp.code = 503  # retryable
            captured["cb"](resp)

        mock_delay.assert_called_once()
        _args, kwargs = mock_delay.call_args
        self.assertTrue(kwargs.get("forum"), "retry must preserve the forum flag")


class TestDiscordGatewayResume(TestCase):
    """A reconnect resumes the bot's gateway session instead of identifying anew."""

    GATEWAY = "wss://gateway.discord.gg/?v=10&encoding=json"
    READY = {
        "op": 0,
        "s": 7,
        "t": "READY",
        "d": {
            "resume_gateway_url": "wss://gateway-resume.discord.gg",
            "session_id": "abc",
            "user": {"id": "42"},
        },
    }

    def _factory(self):
        from evennia.server.portal import discord

        factory = discord.DiscordWebsocketServerFactory(MagicMock(), uid=1)
        factory.gateway = self.GATEWAY
        factory.ws_url = self.GATEWAY
        factory._batched_timer = MagicMock()
        return factory

    def _client(self, factory):
        client = factory.buildProtocol(None)
        client._send_json = MagicMock()
        return client

    @staticmethod
    def _feed(client, data):
        client.onMessage(json.dumps(data).encode("utf-8"), False)

    def _hello(self, client):
        self._feed(client, {"op": 10, "d": {"heartbeat_interval": 41250}})
        return client._send_json.call_args[0][0]

    def test_a_new_socket_resumes_the_session(self):
        factory = self._factory()
        self._feed(self._client(factory), self.READY)

        later = self._client(factory)
        sent = self._hello(later)

        self.assertEqual(sent["op"], 6)
        self.assertEqual(sent["d"]["session_id"], "abc")
        self.assertEqual(sent["d"]["s"], 7)
        # the bot still knows its own messages, which it must not relay back
        self.assertEqual(later.discord_id, "42")

    def test_the_resume_address_carries_version_and_encoding(self):
        from evennia.server.portal.discord import DISCORD_API_VERSION

        factory = self._factory()
        self._feed(self._client(factory), self.READY)

        expected = f"wss://gateway-resume.discord.gg/?v={DISCORD_API_VERSION}&encoding=json"
        self.assertEqual(factory.resume_url, expected)
        # a socket that drops on its own reconnects there too
        self.assertEqual(factory.ws_url, expected)

    def test_a_deliberate_reconnect_closes_without_ending_the_session(self):
        from evennia.server.portal.discord import RESUMABLE_CLOSE

        factory = self._factory()
        client = self._client(factory)
        client.sendClose = MagicMock()
        factory.bot = client
        self._feed(client, self.READY)

        factory.reconnect()

        client.sendClose.assert_called_once_with(RESUMABLE_CLOSE)

    def test_a_reconnect_without_a_session_closes_normally(self):
        factory = self._factory()
        client = self._client(factory)
        client.sendClose = MagicMock()
        factory.bot = client

        factory.reconnect()

        client.sendClose.assert_called_once_with(None)

    def test_a_refused_session_makes_the_next_socket_identify(self):
        factory = self._factory()
        client = self._client(factory)
        self._feed(client, self.READY)

        with mock.patch.object(factory, "reconnect") as reconnect:
            self._feed(client, {"op": 9, "d": False})
        reconnect.assert_called_once()

        self.assertIsNone(factory.session_id)
        self.assertEqual(factory.last_sequence, 0)
        self.assertIsNone(factory.resume_url)
        self.assertEqual(factory.ws_url, self.GATEWAY)
        self.assertEqual(self._hello(self._client(factory))["op"], 2)

    def test_a_resumable_refusal_keeps_the_session(self):
        factory = self._factory()
        client = self._client(factory)
        self._feed(client, self.READY)

        with mock.patch.object(factory, "reconnect"):
            self._feed(client, {"op": 9, "d": True})

        self.assertEqual(self._hello(self._client(factory))["op"], 6)

    def test_resumed_is_not_passed_on_as_an_event(self):
        factory = self._factory()
        self._feed(self._client(factory), self.READY)
        later = self._client(factory)
        later.data_in = MagicMock()

        self._feed(later, {"op": 0, "s": 9, "t": "RESUMED", "d": None})

        later.data_in.assert_not_called()
        self.assertEqual(factory.last_sequence, 9)

    def test_a_client_without_a_factory_keeps_its_own_state(self):
        from evennia.server.portal.discord import DiscordClient

        first = object.__new__(DiscordClient)
        second = object.__new__(DiscordClient)
        first.last_sequence = 5

        self.assertEqual(first.last_sequence, 5)
        self.assertEqual(second.last_sequence, 0)
        self.assertIsNone(second.session_id)


class TestWebclientGoingAwayAuth(TestCase):
    """GOING_AWAY (tab close) must clear the auto-login stamp, except on reboot."""

    class _CSession(dict):
        def save(self):
            self.saved = True

    def _client(self, disconnect_all=False):
        from evennia.server.portal.webclient import WebSocketClient

        client = object.__new__(WebSocketClient)
        client.nonce = 7
        client.resume_token = None
        client.out_buffer = []
        client.sessionhandler = MagicMock()
        client.sessionhandler._disconnect_all = disconnect_all
        client.sendClose = MagicMock()
        client._session_bound = True
        return client

    def test_a_socket_closed_before_its_session_started_keeps_the_stamp(self):
        from evennia.server.portal.webclient import GOING_AWAY

        client = self._client(disconnect_all=False)
        client._session_bound = False
        csession = self._CSession(webclient_authenticated_uid=42, webclient_authenticated_nonce=7)
        client.get_client_session = lambda: csession

        client.onClose(False, code=GOING_AWAY)

        self.assertEqual(csession["webclient_authenticated_uid"], 42)

    def test_tab_close_clears_auto_login_stamp(self):
        from evennia.server.portal.webclient import GOING_AWAY

        client = self._client(disconnect_all=False)
        csession = self._CSession(webclient_authenticated_uid=42, webclient_authenticated_nonce=7)
        client.get_client_session = lambda: csession

        client.onClose(False, code=GOING_AWAY)

        self.assertIsNone(csession["webclient_authenticated_uid"])
        self.assertEqual(csession["webclient_authenticated_nonce"], 0)

    def test_reboot_preserves_auto_login_stamp(self):
        from evennia.server.portal.webclient import GOING_AWAY

        client = self._client(disconnect_all=True)
        csession = self._CSession(webclient_authenticated_uid=42, webclient_authenticated_nonce=7)
        client.get_client_session = lambda: csession

        client.onClose(False, code=GOING_AWAY)

        self.assertEqual(csession["webclient_authenticated_uid"], 42)


class TestAsyncioReconnectHardening(TestCase):
    """Reconnect loops must not retry forever on non-transient errors."""

    def _factory(self):
        f = MagicMock()
        f.stopping = False
        f.bot = None
        f.ssl = False
        f.initialDelay = 0.01
        f.factor = 1.0
        f.maxDelay = 0.01
        return f

    def test_irc_reconnect_breaks_on_non_transient_error(self):
        import asyncio

        from evennia.server.portal import irc

        factory = self._factory()
        loop = asyncio.new_event_loop()
        calls = []

        async def boom(*a, **k):
            calls.append(1)
            raise AttributeError("programming error, not a network blip")

        try:
            asyncio.set_event_loop(loop)
            with mock.patch.object(loop, "create_connection", side_effect=boom):
                loop.run_until_complete(
                    asyncio.wait_for(irc.connect_irc_asyncio(factory), timeout=1)
                )
            # non-transient → exactly one attempt, then break (no infinite retry)
            self.assertEqual(len(calls), 1)
        finally:
            loop.close()
            asyncio.set_event_loop(None)

    def test_ws_reconnect_breaks_on_non_transient_error(self):
        import asyncio

        from evennia.server.portal import ws_protocol

        factory = self._factory()
        factory.ws_url = "ws://localhost:1/"
        loop = asyncio.new_event_loop()
        calls = []

        async def boom(*a, **k):
            calls.append(1)
            raise AttributeError("programming error, not a network blip")

        try:
            asyncio.set_event_loop(loop)
            with mock.patch.object(loop, "create_connection", side_effect=boom):
                loop.run_until_complete(
                    asyncio.wait_for(ws_protocol.connect_ws_asyncio(factory), timeout=1)
                )
            self.assertEqual(len(calls), 1)
        finally:
            loop.close()
            asyncio.set_event_loop(None)

    def test_irc_data_received_wraps_and_closes_on_error(self):
        from evennia.server.portal import irc

        proto = object.__new__(irc._AsyncioIRCClientProtocol)
        proto.session = MagicMock()
        proto.session.dataReceived.side_effect = ValueError("hostile line")

        # must not propagate to the asyncio loop; must close the connection
        proto.data_received(b"garbage")
        proto.session.transport.loseConnection.assert_called_once()


class TestIrcSslFallback(TestCase):
    """The Twisted IRC SSL fallback must verify the server certificate."""

    def test_twisted_ssl_fallback_uses_verifying_context(self):
        from django.test import override_settings

        from evennia.server.portal import irc

        factory = MagicMock()
        factory.ssl = True
        factory.port = 6697
        factory.network = "irc.example.org"

        with (
            mock.patch(
                "evennia.server.portal.asyncio_transport.asyncio_servers_enabled",
                return_value=False,
            ),
            mock.patch.object(irc, "reactor") as mock_reactor,
            mock.patch("twisted.internet.ssl.optionsForClientTLS") as mock_opts,
            override_settings(PORTAL_ASYNCIO_SERVERS=False),
        ):
            irc.connect_irc(factory)

        mock_opts.assert_called_once_with("irc.example.org")
        mock_reactor.connectSSL.assert_called_once()


class _FakePortalSession:
    """A session that can remove other entries from its handler when it disconnects."""

    def __init__(self, handler, sessid, drops=(), fails=False):
        self.handler = handler
        self.sessid = sessid
        self.drops = drops
        self.fails = fails
        self.disconnected = False

    def disconnect(self):
        self.disconnected = True
        for sessid in self.drops:
            self.handler.pop(sessid, None)
        if self.fails:
            raise RuntimeError("socket already gone")


class TestPortalDisconnectAll(TestCase):
    """Closing every session must survive sessions that drop other entries as they go."""

    def test_every_session_is_disconnected_when_one_removes_the_others(self):
        handler = PortalSessionHandler()
        sessions = [
            _FakePortalSession(handler, 1, drops=(2, 3)),
            _FakePortalSession(handler, 2),
            _FakePortalSession(handler, 3),
        ]
        for session in sessions:
            handler[session.sessid] = session

        handler._disconnect_each()

        self.assertTrue(all(session.disconnected for session in sessions))
        self.assertFalse(hasattr(handler, "_disconnect_all"))

    def test_a_failing_disconnect_does_not_strand_the_rest_or_the_flag(self):
        handler = PortalSessionHandler()
        broken = _FakePortalSession(handler, 1, fails=True)
        other = _FakePortalSession(handler, 2)
        handler[1], handler[2] = broken, other

        with mock.patch.object(portalsessionhandler, "log_trace") as traced:
            handler._disconnect_each()

        self.assertTrue(other.disconnected)
        self.assertFalse(hasattr(handler, "_disconnect_all"))
        traced.assert_called_once()

    def test_the_flag_is_set_while_the_sessions_close(self):
        handler = PortalSessionHandler()
        seen = []

        class Watcher(_FakePortalSession):
            def disconnect(self):
                seen.append(hasattr(self.handler, "_disconnect_all"))

        handler[1] = Watcher(handler, 1)

        handler._disconnect_each()

        self.assertEqual(seen, [True])


class TestTelnetMalformedInput(TestCase):
    """Bad bytes from a client are logged for what they are, and not once per packet."""

    def _protocol(self):
        proto = object.__new__(TelnetProtocol)
        proto.transport = Mock()
        proto.transport.client = ("203.0.113.9", 40000)
        return proto

    def test_the_first_bad_input_is_one_info_line_naming_the_client(self):
        proto = self._protocol()

        with (
            mock.patch("evennia.utils.logger.log_info") as info,
            mock.patch("evennia.utils.logger.log_err") as err,
        ):
            proto._note_malformed_input(ValueError("Stumped", b"\xd0"))

        err.assert_not_called()
        info.assert_called_once()
        line = info.call_args.args[0]
        self.assertIn("Malformed telnet input", line)
        self.assertIn("203.0.113.9", line)

    def test_more_bad_input_within_a_minute_is_counted_not_logged(self):
        proto = self._protocol()

        with (
            mock.patch("evennia.server.portal.telnet.time") as fake_time,
            mock.patch("evennia.utils.logger.log_info") as info,
        ):
            fake_time.monotonic.side_effect = [100.0, 110.0, 120.0, 161.0]
            for _ in range(4):
                proto._note_malformed_input(ValueError("Stumped", b"\xd0"))

        self.assertEqual(info.call_count, 2)
        self.assertIn("(2 more from this client since the last line)", info.call_args.args[0])

    def test_dataReceived_hands_a_parser_error_to_the_note_instead_of_raising(self):
        from evennia.server.portal.telnet_parser import Telnet as ParserTelnet

        proto = self._protocol()
        proto.protocol_flags = {}

        with (
            mock.patch.object(
                ParserTelnet, "dataReceived", side_effect=ValueError("Stumped", b"\xd0")
            ),
            mock.patch.object(proto, "_note_malformed_input") as note,
        ):
            proto.dataReceived(b"\xd0")

        note.assert_called_once()


class TestDiscordArchivedThread(TestCase):
    """An edit that Discord refuses because the thread is archived is retried unarchived."""

    ARCHIVED = json.dumps({"message": "Thread is archived", "code": 50083}).encode()

    def _client(self):
        from evennia.server.portal import discord

        client = object.__new__(discord.DiscordClient)
        client._rate_limiter = MagicMock()  # the property builds it on first use
        client._rate_limiter.note_response.return_value = None
        client._rate_limiter.run.side_effect = lambda key, send: send()
        return client

    def _requests(self):
        """Patch the HTTP call; the sent requests and their reply callbacks are collected."""
        from evennia.server.portal import discord

        sent, callbacks = [], []

        class _Pending:
            def addCallback(self, callback):
                callbacks.append(callback)
                return self

        def request(method, url, headers=None, data=None):
            sent.append((method, url, json.loads(data)))
            return _Pending()

        return sent, callbacks, mock.patch.object(discord.http, "request", side_effect=request)

    @staticmethod
    def _reply(code, content=b"{}"):
        response = MagicMock()
        response.code = code
        response.content = content
        return response

    def test_a_rename_of_an_archived_thread_is_retried_with_archived_false(self):
        from evennia.server.portal import discord

        client = self._client()
        sent, callbacks, patched = self._requests()
        with patched, mock.patch.object(discord.logger, "log_err") as log_err:
            client.send_thread_update("123", name="Ticket 7", applied_tags=["9"])
            callbacks[0](self._reply(400, self.ARCHIVED))

        self.assertEqual(len(sent), 2)
        method, url, data = sent[1]
        self.assertEqual(method, "PATCH")
        self.assertTrue(url.endswith("/channels/123"))
        self.assertIs(data["archived"], False)
        self.assertEqual(data["name"], "Ticket 7")
        self.assertEqual(data["applied_tags"], ["9"])
        log_err.assert_not_called()

    def test_a_request_that_already_sets_archived_is_not_retried(self):
        from evennia.server.portal import discord

        client = self._client()
        sent, callbacks, patched = self._requests()
        with patched, mock.patch.object(discord.logger, "log_err") as log_err:
            client.send_thread_archive("123", True)
            callbacks[0](self._reply(400, self.ARCHIVED))

        self.assertEqual(len(sent), 1)
        log_err.assert_called_once()

    def test_the_retry_is_not_repeated_when_it_is_refused_too(self):
        from evennia.server.portal import discord

        client = self._client()
        sent, callbacks, patched = self._requests()
        with patched, mock.patch.object(discord.logger, "log_err") as log_err:
            client.send_thread_update("123", name="Ticket 7")
            callbacks[0](self._reply(400, self.ARCHIVED))
            callbacks[1](self._reply(400, self.ARCHIVED))

        self.assertEqual(len(sent), 2)
        log_err.assert_called_once()

    def test_another_refusal_is_logged_as_before(self):
        from evennia.server.portal import discord

        client = self._client()
        sent, callbacks, patched = self._requests()
        body = json.dumps({"message": "Missing Permissions", "code": 50013}).encode()
        with patched, mock.patch.object(discord.logger, "log_err") as log_err:
            client.send_thread_update("123", name="Ticket 7")
            callbacks[0](self._reply(403, body))

        self.assertEqual(len(sent), 1)
        log_err.assert_called_once()
