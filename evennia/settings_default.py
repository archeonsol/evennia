"""
Master configuration file for Evennia.

NOTE: NO MODIFICATIONS SHOULD BE MADE TO THIS FILE!

All settings changes should be done by copy-pasting the variable and
its value to <gamedir>/server/conf/settings.py.

Hint: Don't copy&paste over more from this file than you actually want
to change.  Anything you don't copy&paste will thus retain its default
value - which may change as Evennia is developed. This way you can
always be sure of what you have changed and what is default behaviour.

"""

import os
import sys

from django.contrib.messages import constants as messages
from django.urls import reverse_lazy

######################################################################
# Evennia base server config
######################################################################

# This is the name of your game. Make it catchy!
SERVERNAME = "Evennia"
# Short one-sentence blurb describing your game. Shown under the title
# on the website and could be used in online listings of your game etc.
GAME_SLOGAN = "The Python MUD/MU* creation system"
# The url address to your server, like mymudgame.com. This should be the publicly
# visible location. This is used e.g. on the web site to show how you connect to the
# game over telnet. Default is localhost (only on your machine).
SERVER_HOSTNAME = "localhost"
# Lockdown mode will cut off the game from any external connections
# and only allow connections from localhost. Requires a cold reboot.
LOCKDOWN_MODE = False
# Controls whether new account registration is available.
# Set to False to lock down the registration page and the create account command.
NEW_ACCOUNT_REGISTRATION_ENABLED = True
# Activate telnet service
TELNET_ENABLED = True
# A list of ports the Evennia telnet server listens on Can be one or many.
TELNET_PORTS = [4000]
# Interface addresses to listen to. If 0.0.0.0, listen to all. Use :: for IPv6.
TELNET_INTERFACES = ["0.0.0.0"]
# Activate Telnet+SSL protocol (SecureSocketLibrary) for supporting clients
SSL_ENABLED = False
# Ports to use for Telnet+SSL
SSL_PORTS = [4003]
# Telnet+SSL Interface addresses to listen to. If 0.0.0.0, listen to all. Use :: for IPv6.
SSL_INTERFACES = ["0.0.0.0"]
# Telnet+SSL certificate issuers. Don't change unless you have issues, e.g. CN may need to be
# changed to your server's hostname.
SSL_CERTIFICATE_ISSUER = {
    "C": "EV",
    "ST": "Evennia",
    "L": "Evennia",
    "O": "Evennia Security",
    "OU": "Evennia Department",
    "CN": "evennia",
}
# Fold output to plain ASCII for telnet clients that have not confirmed they
# decode UTF-8. Game text is Unicode (box-drawing frames, bars, arrows), and a
# client left in ASCII or Latin-1 mode shows each such character as replacement
# diamonds or mojibake. The portal offers UTF-8 through telnet CHARSET, which
# clients like Mudlet and TinTin++ accept on their own; a client that also
# reports the UTF-8 bit in MTTS, or a player who sets `option utf-8 = on`, gets
# Unicode too. Everyone else gets `+`, `-`, `|`, `->` and friends in its place
# (see evennia.utils.textfold). Set False to always send Unicode as-is.
TELNET_ASCII_FALLBACK = True
# OOB (out-of-band) telnet communication allows Evennia to communicate
# special commands and data with enabled Telnet clients. This is used
# to create custom client interfaces over a telnet connection. To make
# full use of OOB, you need to prepare functions to handle the data
# server-side (see INPUT_FUNC_MODULES). TELNET_ENABLED is required for this
# to work.
TELNET_OOB_ENABLED = False
# Activate SSH protocol communication (SecureShell)
SSH_ENABLED = False
# Ports to use for SSH
SSH_PORTS = [4004]
# Interface addresses to listen to. If 0.0.0.0, listen to all. Use :: for IPv6.
SSH_INTERFACES = ["0.0.0.0"]
# Start the evennia django+twisted webserver so you can
# browse the evennia website and the admin interface
# (Obs - further web configuration can be found below
# in the section  'Config for Django web features')
WEBSERVER_ENABLED = True
# How Django is served: "wsgi" (Twisted-WSGI, default) or "asgi" (uvicorn in a
# worker thread, unlocking async views/ORM). Both run in the Server process.
WEB_SERVER = "asgi"
# This is a security setting protecting against host poisoning
# attacks.  It defaults to allowing all. In production, make
# sure to change this to your actual host addresses/IPs.
ALLOWED_HOSTS = ["*"]
# The webserver sits behind a Portal proxy. This is a list
# of tuples (proxyport,serverport) used. The proxyports are what
# the Portal proxy presents to the world. The serverports are
# the internal ports the proxy uses to forward data to the Server-side
# webserver (these should not be publicly open)
WEBSERVER_PORTS = [(4001, 4005)]
# Interface addresses to listen to. If 0.0.0.0, listen to all. Use :: for IPv6.
WEBSERVER_INTERFACES = ["0.0.0.0"]
# IP addresses that may talk to the server in a reverse proxy configuration,
# like NginX or Varnish. These can be either specific IPv4 or IPv6 addresses,
# or subnets in CIDR format - like 192.168.0.0/24 or 2001:db8::/32.
UPSTREAM_IPS = ["127.0.0.1"]
# Salt for SessionRecord.ip_hash in the moderation substrate. Set this explicitly
# and never rotate it: the hash is what lets address history survive the
# retention purge of the raw address, so changing the salt makes every stored
# hash uncomparable with every new one. Empty falls back to SECRET_KEY, which
# ties the same problem to SECRET_KEY rotation instead.
MODERATION_HASH_SALT = ""
# How much wider the IPv6 site allowance is than the per-network one. An IPv6
# customer holds a whole /48 or /56, so counting only /64 lets one subscriber
# multiply the limit by the number of subnets they were assigned. 0 disables
# the site bucket and counts /64 alone.
MODERATION_CONNECT_RATE_SITE_FACTOR = 8
# Message-volume observation. Off by default: "high" is a property of the game
# rather than of the engine, so a game turns this on after watching its own
# numbers. Crossing the threshold raises a flag for staff. It never blocks a
# message, because a limit that blocks will eventually refuse a real player in
# the middle of a scene.
MODERATION_MESSAGE_RATE_ENABLED = False
MODERATION_MESSAGE_RATE_LIMIT = 120
MODERATION_MESSAGE_RATE_WINDOW = 60
MODERATION_MESSAGE_RATE_MAX_KEYS = 4096
# Record a SessionRecord row per connection. Every other moderation feature
# reads that history, so disabling this disables the substrate.
MODERATION_SESSION_CAPTURE_ENABLED = True
# Refuse connections at the portal for active blocking sanctions, before the
# session reaches the Server process.
MODERATION_PORTAL_BLOCK_ENABLED = True
# What to do when the sanction lookup itself fails (database unreachable, and
# so on). False lets the connection through: a fault locking out the entire
# playerbase is a worse outcome than a sanctioned player getting one more
# session. True is the fail-closed reading and refuses everyone instead.
MODERATION_FAIL_CLOSED = False
# Run the session detectors after each session record is written. They only
# ever write ModerationFlag rows for staff review; nothing here sanctions.
MODERATION_DETECTION_ENABLED = True
# How far back detectors look when asking who else used a key. 0 means forever.
MODERATION_DETECTION_LOOKBACK_DAYS = 90
# Local MaxMind GeoLite2 databases, read once per process and never over the
# network: a connect-time lookup against a third-party service would put every
# player's address in somebody else's log and a login behind somebody else's
# uptime. Empty disables address enrichment entirely. Requires `maxminddb`.
MODERATION_GEOIP_ASN_DB = ""
MODERATION_GEOIP_COUNTRY_DB = ""
# Where the refresh job fetches the hosting-ASN denylist and the Tor exit list.
# Both are optional; an empty URL leaves that list alone.
MODERATION_DATACENTER_ASN_URL = ""
MODERATION_TOR_EXIT_URL = "https://check.torproject.org/torbulkexitlist"
MODERATION_DISPOSABLE_DOMAIN_URL = ""
# Age at which the stored lists are reported stale by the boot advisory.
MODERATION_NETWORK_LIST_MAX_AGE_DAYS = 45
# Cookie holding the signed device token. Deliberately readable by scripts: the
# page mirrors it into localStorage and IndexedDB and restores it from whichever
# copy survives, which an HttpOnly cookie cannot participate in. The token is
# not a credential and authorizes nothing.
MODERATION_DEVICE_COOKIE = "device_id"
# A signup burst is several accounts created inside one window that all connect
# from one network. One is ordinary and a household is two or three, so the
# default names the case worth a person's attention rather than every family.
# Portal connection rate limit, counted per /24 or /64 in the Portal process.
# No cache and no database: a round trip per connection would add reactor I/O
# during exactly the floods this exists to survive. Private and loopback
# addresses are never limited, so a misconfigured proxy cannot refuse every web
# session. Set the limit to 0 to disable.
MODERATION_CONNECT_RATE_ENABLED = True
MODERATION_CONNECT_RATE_LIMIT = 20
MODERATION_CONNECT_RATE_WINDOW = 60
# Networks tracked at once. The least recently seen is dropped past this, which
# is what keeps the counter map from growing with uptime.
MODERATION_CONNECT_RATE_MAX_KEYS = 4096

# Retention. Raw addresses are cleared after the first window; ip_hash, cidr and
# asn survive it, so history stays usable for moderation without the addresses
# themselves still being held. Whole rows go after the second. 0 disables either.
MODERATION_IP_RETENTION_DAYS = 90
MODERATION_SESSION_RETENTION_DAYS = 365

MODERATION_SIGNUP_BURST_HOURS = 24
MODERATION_SIGNUP_BURST_ACCOUNTS = 3
# The webserver uses threadpool for handling requests. This will scale
# with server load. Set the minimum and maximum number of threads it
# may use as (min, max) (must be > 0)
WEBSERVER_THREADPOOL_LIMITS = (1, 20)
# Start the evennia webclient. This requires the webserver to be running and
# offers the fallback ajax-based webclient backbone for browsers not supporting
# the websocket one.
WEBCLIENT_ENABLED = True
# Activate Websocket support for modern browsers. If this is on, the
# default webclient will use this and only use the ajax version if the browser
# is too old to support websockets. Requires WEBCLIENT_ENABLED.
WEBSOCKET_CLIENT_ENABLED = True
# Server-side websocket port to open for the webclient. Note that this value will
# be dynamically encoded in the webclient html page to allow the webclient to call
# home. If the external encoded value needs to be different than this, due to
# working through a proxy or docker port-remapping, the environment variable
# WEBCLIENT_CLIENT_PROXY_PORT can be used to override this port only for the
# front-facing client's sake.
WEBSOCKET_CLIENT_PORT = 4002
# Interface addresses to listen to. If 0.0.0.0, listen to all. Use :: for IPv6.
WEBSOCKET_CLIENT_INTERFACE = "0.0.0.0"
# Seconds between WebSocket pings from the Portal to each web client (0 turns
# them off). Browsers answer a protocol ping without running page code, so this
# keeps idle connections open through NATs and proxies that forget a silent
# flow, and it is how the Portal notices a client that vanished without a close.
WEBCLIENT_PING_DELAY = 20
# Seconds with nothing at all from a web client (not even a pong) before the
# Portal takes it to be gone and drops the link. Never less than two pings.
WEBCLIENT_PING_TIMEOUT = 60
# Seconds a signed-in web session outlives a dropped connection. A phone that
# changes network or sleeps briefly reconnects into the same session: no logout
# or login, and the output it missed is replayed. Only quitting or being
# disconnected by the server ends a session at once. 0 turns this off.
WEBCLIENT_RESUME_GRACE = 90
# Seconds a signed-in web session outlives a closed or reloaded page. A browser
# closes the connection the same way for both, so a reloaded page that comes
# back in time takes the session over and is sent its scrollback again. A closed
# tab ends the session and signs the browser out when this runs out. 0 ends it
# at once.
WEBCLIENT_LEAVE_GRACE = 15
# Whether a web client tab that connects while hidden waits until it is shown
# before its session starts. A background tab, or a phone that wakes for a
# moment, otherwise logs its character in and out each time it reconnects.
WEBCLIENT_DEFER_HIDDEN = True
# Actual URL for webclient component to reach the websocket. You only need
# to set this if you know you need it, like using some sort of proxy setup.
# If given it must be on the form "ws[s]://hostname[:port]". If left at None,
# the client will itself figure out this url based on the server's hostname.
# e.g. ws://external.example.com or wss://external.example.com:443
WEBSOCKET_CLIENT_URL = None
# Ordered list of WebSocket subprotocols the server will accept during
# RFC 6455 Sec-WebSocket-Protocol negotiation. The first protocol in this
# list that matches a client's offered protocols will be selected.
# Removing a subprotocol from this list disables it for clients that
# explicitly negotiate via Sec-WebSocket-Protocol.
# Set to None to accept all built-in formats. Set to [] to disable all
# subprotocol negotiation.
# Note: Evennia's built-in webclient explicitly sends
# Sec-WebSocket-Protocol: v1.evennia.com and therefore requires
# "v1.evennia.com" to remain in this list in order to connect successfully.
# External/legacy third-party clients that do not send any
# Sec-WebSocket-Protocol header are still accepted and always receive the
# v1.evennia.com message format, regardless of this setting.
# See https://mudstandards.org/websocket/ for details on the standard
# subprotocols.
WEBSOCKET_SUBPROTOCOLS = [
    # Azaban: our own shell protocol (structured RenderNode delivery). First so
    # the Svelte shell negotiates it when offered; other clients fall through.
    "azaban.v1",
    "json.mudstandards.org",
    "gmcp.mudstandards.org",
    "terminal.mudstandards.org",
    "v1.evennia.com",
]
# Azaban shell (azaban.v1) public endpoint allowlist. The Azaban decoder routes
# a client 'req'/'oob' frame's action name into the inputfunc namespace; without
# an allowlist any global inputfunc name is reachable. Set this to an iterable of
# permitted action names ("action" or namespace-qualified "ns:action") to enforce
# deny-by-default: only listed actions are routed, everything else is dropped.
# When None (default) routing is permissive (a one-time log warns), except that a
# small always-denied set of introspection/admin inputfuncs is blocked regardless.
AZABAN_PUBLIC_ACTIONS = None
# This determine's whether Evennia's custom admin page is used, or if the
# standard Django admin is used.
EVENNIA_ADMIN = True
# The Server opens an AMP port so that the portal can
# communicate with it. This is an internal functionality of Evennia, usually
# operating between two processes on the same machine. You usually don't need to
# change this unless you cannot use the default AMP port/host for
# whatever reason.
AMP_HOST = "localhost"
AMP_PORT = 4006
AMP_INTERFACE = "127.0.0.1"
# Portal<->Server session/admin IPC: redis Streams (plain XREAD/XADD).
# Legacy AMP TCP between Portal and Server is removed; AMP_PORT is launcher-only.
SERVER_PORTAL_BUS = "redis"
REDIS_BUS_URL = "redis://127.0.0.1:6379/1"
REDIS_BUS_PREFIX = "evennia:bus"
SERVER_WORKER_ID = "0"  # distinct per Server worker once multi-worker lands
# Bus transport caps. None keeps the module default
# (evennia/server/redis_transport.py); set an int to tune a busy deployment.
# Explicit values are cast to int and floored at 1
# (evennia.utils.utils.resolve_setting, the convention for engine tunables).
# Ordinary admission reserves headroom for control/handshake frames. On the
# outgoing path, capacity pressure rejects the frame as backpressure instead
# of failing the transport; an exhausted incoming delivery queue does fail
# the transport (see Redis-Bus-Delivery.md).
REDIS_BUS_MAX_ENTRIES = None
REDIS_BUS_MAX_BYTES = None
REDIS_BUS_DATA_ENTRIES = None
REDIS_BUS_DATA_BYTES = None
REDIS_BUS_WRITE_BATCH = None
REDIS_BUS_READ_BATCH = None
# Seconds without a peer heartbeat before the bus handshake declares the peer
# gone and rebuilds its transport. The original four-second lease was shorter
# than a healthy reactor can legitimately run synchronous game/DB work, so
# long turns were misread as dead peers and caused session reconciliation
# churn. Real process death still fails fast through the Redis connection;
# this lease only needs to bound silence. None keeps the code default lease
# (BusHandshake.timeout); values below the 1-second heartbeat are floored to it.
# Widening this governs liveness and handshake-attempt recovery only; the
# replay/staleness defenses are bounded by BUS_HANDSHAKE_STALENESS.
BUS_HANDSHAKE_TIMEOUT = 12.0
# Seconds a handshake offer, snapshot confirmation, or pending discovery frame
# stays acceptable: the replay bound on session-state authority. Deliberately
# separate from the liveness lease above: widening the lease to tolerate long
# synchronous turns must not widen the window in which stale challenges and
# delayed final acks are accepted. None keeps the code default of four seconds
# (BusHandshake.staleness, the original lease value); values are floored at the
# 1-second heartbeat and capped at BUS_HANDSHAKE_TIMEOUT.
BUS_HANDSHAKE_STALENESS = None
# Narrative render bounds. None keeps the module default (256 entity references
# per node; 256 spans per segment and 256 span segments per node). Raise
# RENDER_MAX_REFS for reference-heavy nodes and RENDER_MAX_SPANS for very
# crowded scenes, where a room view carries a span per visible character per
# detail line.
RENDER_MAX_REFS = None
RENDER_MAX_SPANS = None

# Evennia is synchronous-by-default: game code, hooks, scripts and boot make
# blocking Django ORM calls on the single event-loop thread. Opt out of Django's
# async-safety guard for the asyncio bootstrap (one thread, no true concurrency).
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

# (T3) Run the Portal's telnet/websocket/ssh listeners + web reverse-proxy as
# native asyncio servers (loop.create_server / h11+httpx proxy). When True,
# Twisted TCPServer fallbacks for those listeners are not used. Off by default;
# prod enables this.
PORTAL_ASYNCIO_SERVERS = True

# (T3 S8/S9) Start Portal/Server via ``python portal.py`` / ``python server.py``
# on a native asyncio loop. The legacy ``twistd`` entrypoint is retired.
EVENNIA_ASYNCIO_BOOTSTRAP = True


# Path to the lib directory containing the bulk of the codebase's code.
EVENNIA_DIR = os.path.dirname(os.path.abspath(__file__))
# Path to the game directory (containing the server/conf/settings.py file)
# This is dynamically created- there is generally no need to change this!
if EVENNIA_DIR.lower() == os.getcwd().lower() or (
    sys.argv[1] == "test" if len(sys.argv) > 1 else False
):
    # unittesting mode
    GAME_DIR = os.getcwd()
else:
    # Fallback location (will be replaced by the actual game dir at runtime)
    GAME_DIR = os.path.join(EVENNIA_DIR, "game_template")
    for i in range(10):
        gpath = os.getcwd()
        if "server" in os.listdir(gpath):
            if os.path.isfile(os.path.join("server", "conf", "settings.py")):
                GAME_DIR = gpath
                break
        os.chdir(os.pardir)
# Place to put log files, how often to rotate the log and how big each log file
# may become before rotating.
LOG_DIR = os.path.join(GAME_DIR, "server", "logs")
SERVER_LOG_FILE = os.path.join(LOG_DIR, "server.log")
SERVER_LOG_DAY_ROTATION = 7
SERVER_LOG_MAX_SIZE = 1000000
PORTAL_LOG_FILE = os.path.join(LOG_DIR, "portal.log")
PORTAL_LOG_DAY_ROTATION = 7
PORTAL_LOG_MAX_SIZE = 1000000
# The http log is usually only for debugging since it's very spammy
HTTP_LOG_FILE = os.path.join(LOG_DIR, "http_requests.log")
# if this is set to the empty string, lockwarnings will be turned off.
LOCKWARNING_LOG_FILE = os.path.join(LOG_DIR, "lockwarnings.log")
# Number of lines to append to rotating channel logs when they rotate
CHANNEL_LOG_NUM_TAIL_LINES = 20
# Max size (in bytes) of channel log files before they rotate.
# Minimum is 1000 (1kB) but should usually be larger.
CHANNEL_LOG_ROTATE_SIZE = 1000000
# Rotated server/portal logs (e.g. server.log.2026_06_10__1) are never removed by
# Twisted rotation alone. These settings prune old backups automatically.
# Set both retention and max_backups to 0 to disable pruning entirely.
LOG_ROTATED_RETENTION_DAYS = 14
LOG_ROTATED_MAX_BACKUPS = 30
LOG_ROTATED_PRUNE_NAMES = (
    "server.log",
    "portal.log",
    "http_requests.log",
    "lockwarnings.log",
)
# Minimum seconds between prune scans during active rotation (startup always prunes).
LOG_ROTATED_PRUNE_MIN_INTERVAL = 3600
# Unused by default, but used by e.g. the MapSystem contrib. A place for storing
# semi-permanent data and avoid it being rebuilt over and over. It is created
# on-demand only.
CACHE_DIR = os.path.join(GAME_DIR, "server", ".cache")
# Local time zone for this installation. All choices can be found here:
# http://www.postgresql.org/docs/8.0/interactive/datetime-keywords.html#DATETIME-TIMEZONE-SET-TABLE
TIME_ZONE = "UTC"
# Activate time zone in datetimes
USE_TZ = True
# Authentication backends. This is the code used to authenticate a user.
AUTHENTICATION_BACKENDS = ["evennia.web.utils.backends.CaseInsensitiveModelBackend"]
# Language code for this installation. All choices can be found here:
# http://www.w3.org/TR/REC-html40/struct/dirlang.html#langcodes
LANGUAGE_CODE = "en-us"
# How long time (in seconds) a user may idle before being logged
# out. This can be set as big as desired. A user may avoid being
# thrown off by sending the empty system command 'idle' to the server
# at regular intervals. Set <=0 to deactivate idle timeout completely.
IDLE_TIMEOUT = -1
# The idle command can be sent to keep your session active without actually
# having to spam normal commands regularly. It gives no feedback, only updates
# the idle timer. Note that "idle" will *always* work, even if a different
# command-name is given here; this is because the webclient needs a default
# to send to avoid proxy timeouts.
IDLE_COMMAND = "idle"
# The set of encodings tried. An Account object may set an attribute "encoding" on
# itself to match the client used. If not set, or wrong encoding is
# given, this list is tried, in order, aborting on the first match.
# Add sets for languages/regions your accounts are likely to use.
# (see http://en.wikipedia.org/wiki/Character_encoding)
# Telnet default encoding, unless specified by the client, will be ENCODINGS[0].
ENCODINGS = ["utf-8", "latin-1", "ISO-8859-1"]
# Regular expression applied to all output to a given session in order
# to strip away characters (usually various forms of decorations) for the benefit
# of users with screen readers. Note that ANSI/MXP doesn't need to
# be stripped this way, that is handled automatically.
SCREENREADER_REGEX_STRIP = r"\+-+|\+$|\+~|--+|~~+|==+"
# MXP support means the ability to show clickable links in the client. Clicking
# the link will execute a game command. It's a way to add mouse input to the game.
MXP_ENABLED = True
# If this is set, MXP can only be sent by the server and not added from the
# client side. Disabling this is a potential security risk because it could
# allow malevolent players to lure others to execute commands they did not
# intend to.
MXP_OUTGOING_ONLY = True
# Database objects are cached in what is known as the idmapper. The idmapper
# caching results in a massive speedup of the server (since it dramatically
# limits the number of database accesses needed) and also allows for
# storing temporary data on objects. It is however also the main memory
# consumer of Evennia. With this setting the cache can be capped and
# flushed when it reaches a certain size. Minimum is 50 MB but it is
# not recommended to set this to less than 100 MB for a distribution
# system.
# Empirically, N_objects_in_cache ~ ((RMEM - 35) / 0.0157):
#  mem(MB)   |  objs in cache   ||   mem(MB)   |   objs in cache
#      50    |       ~1000      ||      800    |     ~49 000
#     100    |       ~4000      ||     1200    |     ~75 000
#     200    |      ~10 000     ||     1600    |    ~100 000
#     500    |      ~30 000     ||     2000    |    ~125 000
# Note that the estimated memory usage is not exact (and the cap is only
# checked every 5 minutes), so err on the side of caution if
# running on a server with limited memory. Also note that Python
# will not necessarily return the memory to the OS when the idmapper
# flashes (the memory will be freed and made available to the Python
# process only). How many objects need to be in memory at any given
# time depends very much on your game so some experimentation may
# be necessary (use @server to see how many objects are in the idmapper
# cache at any time). Setting this to None disables the cache cap.
IDMAPPER_CACHE_MAXSIZE = 400  # (MB)
# Automatic pressure sweeps yield between bounded object batches so cache
# maintenance cannot monopolize one reactor turn. Explicit/admin flushes retain
# their synchronous contract.
IDMAPPER_FLUSH_BATCH_SIZE = 100
IDMAPPER_FLUSH_BATCH_BUDGET_MS = 10.0
# This determines how many connections per second the Portal should
# accept, as a DoS countermeasure. If the rate exceeds this number, incoming
# connections will be queued to this rate, so none will be lost.
# Must be set to a value > 0.
MAX_CONNECTION_RATE = 2
# Determine how many commands per second a given Session is allowed
# to send to the Portal via a connected protocol. Too high rate will
# drop the command and echo a warning. Note that this will also cap
# OOB messages so don't set it too low if you expect a lot of events
# from the client! To turn the limiter off, set to <= 0.
MAX_COMMAND_RATE = 80
# The warning to echo back to users if they send commands too fast
COMMAND_RATE_WARNING = "You entered commands too fast. Wait a moment and try again."
# custom, extra commands to add to the `evennia` launcher. This is a dict
# of {'cmdname': 'path.to.callable', ...}, where the callable will be passed
# any extra args given on the command line. For example `evennia cmdname foo bar`.
EXTRA_LAUNCHER_COMMANDS = {}

# Determine how large of a string can be sent to the server in number
# of characters. If they attempt to enter a string over this character
# limit, we stop them and send a message. To make unlimited, set to
# 0 or less.
MAX_CHAR_LIMIT = 6000
# The warning to echo back to users if they enter a very large string
MAX_CHAR_LIMIT_WARNING = (
    "You entered a string that was too long. Please break it up into multiple parts."
)
# If this is true, errors and tracebacks from the engine will be
# echoed as text in-game as well as to the log. This can speed up
# debugging. OBS: Showing full tracebacks to regular users could be a
# security problem -turn this off in a production game!
IN_GAME_ERRORS = True
# Default masking regexes used by security/audit logging to avoid writing
# cleartext credentials to logs. Each entry is a dict mapping an arbitrary
# label to a regex with a named group `(?P<secret>...)` indicating what to mask.
# You can override this list in your settings.py, or append to it to support
# custom login/password commands:
#     AUDIT_MASKS += [{"mycmd": r"^mycmd\\s+(?P<secret>.+)$"}]
AUDIT_MASKS = [
    {"connect": r'^\s*(?:connect|conn|con|co)\s+("[^"]+"|[^\s]+)\s+(?P<secret>.+)$'},
    {"create": r'^\s*(?:create|cre|cr)\s+("[^"]+"|[^\s]+)\s+(?P<secret>.+)$'},
    {"userpassword": r'^(?:\s*@us\w*|[@\s]*userp\w*)(?:/\S*)?\s+(".+?"|[^=]+?)\s*=\s*(?P<secret>.+)$'},
    {"userpassword": r"^.*new password set to '(?P<secret>[^']+)'\."},
    {"userpassword": r"^.* has changed your password to '(?P<secret>[^']+)'\."},
    {"password": r"^(?:\s*@pas\w*|[@\s]*pass\w*)(?:/\S*)?\s+(?P<secret>.*)$"},
    # Legacy typo-tolerant variants (kept for backwards compatibility with auditing behavior).
    {"connect": r'^[@\s]*[connect]{5,8}\s+(".+?"|[^\s]+)\s+(?P<secret>.+)$'},
    {"connect": r"^[@\s]*[connect]{5,8}\s+(?P<secret>[\w]+)$"},
    {"create": r'^[^@]?c[create]{4,5}\s+(\w+|".+?")\s+(?P<secret>[\w]+)$'},
    {"create": r"^[^@]?c[create]{4,5}\s+(?P<secret>[\w]+)$"},
]
# Broadcast "Server restart"-like messages to all sessions.
BROADCAST_SERVER_RESTART_MESSAGES = True

######################################################################
# Evennia Database config
######################################################################

# Database config syntax:
# ENGINE - path to the the database backend. Possible choices are:
#            'django.db.backends.sqlite3', (default)
#            'django.db.backends.mysql',
#            'django.db.backends.postgresql',
#            'django.db.backends.oracle' (untested).
# NAME - database name, or path to the db file for sqlite3
# USER - db admin (unused in sqlite3)
# PASSWORD - db admin password (unused in sqlite3)
# HOST - empty string is localhost (unused in sqlite3)
# PORT - empty string defaults to localhost (unused in sqlite3)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.getenv("TEST_DB_PATH", os.path.join(GAME_DIR, "server", "evennia.db3")),
        "USER": "",
        "PASSWORD": "",
        "HOST": "",
        "PORT": "",
    }
}
# PRAGMA (directives) for the default Sqlite3 database operations. This can be used to tweak
# performance for your setup. Don't change this unless you know what you are doing. Also
# be careful to change for an already populated database.
SQLITE3_PRAGMAS = (
    "PRAGMA cache_size=10000",
    "PRAGMA synchronous=OFF",
    "PRAGMA count_changes=OFF",
    "PRAGMA temp_store=2",
)

# How long the django-database connection should be kept open, in seconds.
# If you get errors about the database having gone away after long idle
# periods, shorten this value (e.g. MySQL defaults to a timeout of 8 hrs)
CONN_MAX_AGE = 3600 * 7
# When removing or renaming models, such models stored in Attributes may
# become orphaned and will return as None. If the change is a rename (that
# is, there is a 1:1 pk mapping between the old and the new), the unserializer
# can convert old to new when retrieving them. This is a list of tuples
# (old_natural_key, new_natural_key). Note that Django ContentTypes'
# natural_keys are themselves tuples (appname, modelname). Creation-dates will
# not be checked for models specified here. If new_natural_key does not exist,
# `None` will be returned and stored back as if no replacement was set.
ATTRIBUTE_STORED_MODEL_RENAME = [
    (("players", "playerdb"), ("accounts", "accountdb")),
    (("typeclasses", "defaultplayer"), ("typeclasses", "defaultaccount")),
]
# Default type of autofield (required by Django), which defines the type of
# primary key fields for all tables. This type is guaranteed to be at least a
# 64-bit integer.
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

######################################################################
# Evennia webclient options
######################################################################

# default webclient options (without user changing it)
WEBCLIENT_OPTIONS = {
    # Gags prompts in output window and puts them on the input bar
    "gagprompt": True,
    # Shows help files in a new popup window instead of in-pane
    "helppopup": False,
    # Shows notifications of new messages as popup windows
    "notification_popup": False,
    # Plays a sound for notifications of new messages
    "notification_sound": False,
}

######################################################################
# Evennia pluggable modules
######################################################################
# Plugin modules extend Evennia in various ways. In the cases with no
# existing default, there are examples of many of these modules
# in contrib/examples.

# The command parser module to use. See the default module for which
# functions it must implement. The trie-backed parser (default since
# 6.0.0+underspire.11) collects candidate commands via a token-prefix
# trie before evaluating ``cmd.match()`` and falls back to the linear
# parser when the trie yields no candidates. To opt out, set this to
# ``"evennia.commands.cmdparser.cmdparser"`` (the linear parser is kept
# for compatibility).
COMMAND_PARSER = "evennia.commands.cmdparser_trie.cmdparser"
# When True, the trie parser short-circuits ``cmd.match()`` for the sole
# candidate when the command class does not override ``match`` and is
# not an exit. Honors ``arg_regex``.
COMMAND_PARSER_TRIE_FASTPATH = True
# When True, a first input token that uniquely prefixes exactly one
# command key is rewritten to that key before matching (so e.g. ``l``
# resolves to ``look`` when no other root key starts with ``l``).
COMMAND_PARSER_TRIE_ABBREV = True
# When True, the cmdhandler's no-match fallback offers a Levenshtein-
# based suggestion ("Maybe you meant ...?"). Only fires if no custom
# CMD_NOMATCH command is registered.
COMMAND_FUZZY_SUGGESTIONS_ENABLED = True
# Maximum Levenshtein distance for a key/alias to count as a fuzzy
# no-match suggestion.
COMMAND_FUZZY_SUGGESTIONS_MAX_DIST = 2
# Maximum number of fuzzy no-match suggestions to surface.
COMMAND_FUZZY_SUGGESTIONS_LIMIT = 3
# On a multi-match when searching objects or commands, the user has the
# ability to search again with an index marker that differentiates
# the results. If multiple "box" objects are found, they can by default
# be separated as box-1, box-2. Below you can change the regular expression
# used. The regex must have two capturing groups (?P<number>...) and
# (?P<name>...) - the default parser expects this. It may also have an
# optional (?P<args>...) group. It should also involve a number starting
# from 1. When changing this you must also update SEARCH_MULTIMATCH_TEMPLATE
# to properly describe the syntax.
SEARCH_MULTIMATCH_REGEX = r"^(?P<number>[0-9]+)-(?P<name>.*)(?P<args>(?:\s.*)?)$"
# To display multimatch errors in various listings we must display
# the syntax in a way that matches what SEARCH_MULTIMATCH_REGEX understand.
# The template will be populated with data and expects the following markup:
# {label} - what to type to pick this match: the row's ordinal and the typed
# name ("first knife", "other knife"); {name} - the name (key) of the
# multimatched entity; {aliases} - eventual aliases for the entity; {info} -
# extra info (location hints, #dbrefs). Legacy templates may still use {number}
# instead of {label}. Don't forget a line break if you want one match per line.
SEARCH_MULTIMATCH_TEMPLATE = " {label}: {name}{aliases}{info}\n"
# Callable path for parsing multimatch input (ordinals, last, other, N-name).
SEARCH_MULTIMATCH_INPUT = "evennia.utils.multimatch.parse_multimatch_input"
# When True, a single unambiguous inventory-only or room-only multimatch is picked silently.
SEARCH_MULTIMATCH_AUTOPICK = True
# Location scope prefixes: my/mine -> inventory, here/room -> location, worn -> worn gear.
SEARCH_MULTIMATCH_LOCATION_PREFIXES = {
    "my": "inventory",
    "mine": "inventory",
    "here": "location",
    "room": "location",
    "worn": "worn",
}
# Optional callable path (obj, caller) -> bool for worn scope; None uses tag/attr default.
SEARCH_MULTIMATCH_WORN_FILTER = None
# The handler that outputs errors when using any API-level search
# (not manager methods). This function should correctly report errors
# both for command- and object-searches. This allows full control
# over the error output (it uses SEARCH_MULTIMATCH_TEMPLATE by default).
SEARCH_AT_RESULT = "evennia.utils.utils.at_search_result"
# When True, run `ftfy.fix_text` on every raw command string at the
# cmdhandler entry, repairing mojibake and other encoding artefacts before
# cmdset merging and parsing. Costs one regex sweep per dispatched command;
# set False to skip if you need raw byte-for-byte input through to commands.
INPUT_FTFY_NORMALIZE = True
# The module holding text strings for the connection screen.
# This module should contain one or more variables
# with strings defining the look of the screen.
CONNECTION_SCREEN_MODULE = "server.conf.connection_screens"
# Delay to use before sending the evennia.syscmdkeys.CMD_LOGINSTART Command
# when a new session connects (this defaults the unloggedin-look for showing
# the connection screen). The delay is useful mainly for telnet, to allow
# client/server to establish client capabilities like color/mxp etc before
# sending any text. A value of 0.3 should be enough. While a good idea, it may
# cause issues with menu-logins and autoconnects since the menu will not have
# started when the autoconnects starts sending menu commands.
DELAY_CMD_LOGINSTART = 0.3
# A module that must exist - this holds the instructions Evennia will use to
# first prepare the database for use (create user #1 and Limbo etc). Only override if
# you really know what # you are doing. If replacing, it must contain a function
# handle_setup(stepname=None). The function will start being called with no argument
# and is expected to maintain a named sequence of steps. Once each step is completed, it
# should be saved with ServerConfig.objects.conf('last_initial_setup_step', stepname)
# on a crash, the system will continue by calling handle_setup with the last completed
# step. The last step in the sequence must be named 'done'. Once this key is saved,
# initialization will not run again.
INITIAL_SETUP_MODULE = "evennia.server.initial_setup"
# An optional module that, if existing, must hold a function
# named at_initial_setup(). This hook method can be used to customize
# the server's initial setup sequence (the very first startup of the system).
# The check will fail quietly if module doesn't exist or fails to load.
AT_INITIAL_SETUP_HOOK_MODULE = "server.conf.at_initial_setup"
# Module(s) containing custom at_server_init(), at_server_start(),
# at_server_reload() and at_server_stop() methods. These methods will be called
# every time the server starts, reloads and resets/stops
# respectively. Can be given as a single path or a list of paths. If a list,
# each module's hooks will be called in list order.
AT_SERVER_STARTSTOP_MODULE = "server.conf.at_server_startstop"
# Module paths declaring recurring systems for the system scheduler
# (evennia.utils.systems). Each module must define a register_systems()
# callable that registers at least one system; a listed module that fails to
# import or registers nothing is a startup error. Engine-owned systems load
# first regardless of this setting.
SYSTEM_MODULES = []
# List of one or more module paths to modules containing a function start_
# plugin_services(application). This module will be called with the main
# Evennia Server application when the Server is initiated.
# It will be called last in the startup sequence.
SERVER_SERVICES_PLUGIN_MODULES = ["server.conf.server_services_plugins"]
# List of one or more module paths to modules containing a function
# start_plugin_services(application). This module will be called with the
# main Evennia Portal application when the Portal is initiated.
# It will be called last in the startup sequence.
PORTAL_SERVICES_PLUGIN_MODULES = ["server.conf.portal_services_plugins"]
# Module holding MSSP meta data. This is used by MUD-crawlers to determine
# what type of game you are running, how many accounts you have etc.
MSSP_META_MODULE = "server.conf.mssp"
# Module for web plugins.
WEB_PLUGINS_MODULE = "server.conf.web_plugins"
# Tuple of modules implementing lock functions. All callable functions
# inside these modules will be available as lock functions.
# Module holding handlers for managing incoming data from the client. These
# will be loaded in order, meaning functions in later modules may overload
# previous ones if having the same name.
INPUT_FUNC_MODULES = ["evennia.server.inputfuncs", "server.conf.inputfuncs"]
# Modules that register OOB events into the protocol catalog (see
# evennia.server.protocol). The engine's core events plus any game modules.
# The server sends only registered commands, so a module that fails to import
# stops server start.
PROTOCOL_EVENT_MODULES = ["evennia.server.protocol.core_events"]
# If True, each outgoing session frame is validated against the typed outputfunc
# catalog (evennia.server.protocol.outputfuncs) and mismatches are logged. The
# frame is still sent either way; this is a dev/debug aid, off by default.
VALIDATE_OUTPUT_FRAMES = False
# Modules that contain prototypes for use with the spawner mechanism.
PROTOTYPE_MODULES = ["world.prototypes"]
# Modules containining Prototype functions able to be embedded in prototype
# definitions from in-game.
PROT_FUNC_MODULES = ["evennia.prototypes.protfuncs"]
# Module holding settings/actions for the dummyrunner program (see the
# dummyrunner for more information)
DUMMYRUNNER_SETTINGS_MODULE = "evennia.server.profiling.dummyrunner_settings"
# Mapping to extend Evennia's normal ANSI color tags. The mapping is a list of
# tuples mapping the exact tag (not a regex!) to the ANSI convertion, like
# `(r"%c%r", ansi.ANSI_RED)` (the evennia.utils.ansi module contains all
# ANSI escape sequences). Default is to use `|` and `|[` -prefixes.
COLOR_ANSI_EXTRA_MAP = []
# Extend the available regexes for adding XTERM256 colors in-game. This is given
# as a list of regexes, where each regex must contain three anonymous groups for
# holding integers 0-5 for the red, green and blue components Default is
# is r'\|([0-5])([0-5])([0-5])', which allows e.g. |500 for red.
# XTERM256 foreground color replacement
COLOR_XTERM256_EXTRA_FG = []
# XTERM256 background color replacement. Default is \|\[([0-5])([0-5])([0-5])'
COLOR_XTERM256_EXTRA_BG = []
# Extend the available regexes for adding XTERM256 grayscale values in-game. Given
# as a list of regexes, where each regex must contain one anonymous group containing
# a single letter a-z to mark the level from white to black. Default is r'\|=([a-z])',
# which allows e.g. |=k for a medium gray.
# XTERM256 grayscale foreground
COLOR_XTERM256_EXTRA_GFG = []
# XTERM256 grayscale background. Default is \|\[=([a-z])'
COLOR_XTERM256_EXTRA_GBG = []
# ANSI does not support bright backgrounds, so Evennia fakes this by mapping it to
# XTERM256 backgrounds where supported. This is a list of tuples that maps the wanted
# ansi tag (not a regex!) to a valid XTERM256 background tag, such as `(r'{[r', r'{[500')`.
COLOR_ANSI_XTERM256_BRIGHT_BG_EXTRA_MAP = []
# If set True, the above color settings *replace* the default |-style color markdown
# rather than extend it.
COLOR_NO_DEFAULT = False


######################################################################
# Default command sets and commands
######################################################################

# Command set used on session before account has logged in
CMDSET_UNLOGGEDIN = "commands.default_cmdsets.UnloggedinCmdSet"
# (Note that changing these three following cmdset paths will only affect NEW
# created characters/objects, not those already in play. So if you want to
# change this and have it apply to every object, it's recommended you do it
# before having created a lot of objects (or simply reset the database after
# the change for simplicity)).
# Command set used on the logged-in session
CMDSET_SESSION = "commands.default_cmdsets.SessionCmdSet"
# Default set for logged in account with characters (fallback)
CMDSET_CHARACTER = "commands.default_cmdsets.CharacterCmdSet"
# Command set for accounts without a character (ooc)
CMDSET_ACCOUNT = "commands.default_cmdsets.AccountCmdSet"

# Location to search for cmdsets if full path not given
CMDSET_PATHS = ["commands", "evennia", "evennia.contrib"]
# Max number of merged cmdsets to keep cached. When full, the least recently used
# entry is evicted. Increase if your game has many unique rooms/objects; decrease
# to save memory.
CMDSET_MERGE_CACHE_MAXSIZE = 1000
# Game/plugin capability registration modules. Import errors and unresolved
# references fail startup rather than silently removing authority.
AUTHORIZATION_CAPABILITY_MODULES = ()
AUTHORIZATION_POLICY_MODULES = ()
# One-time R3F import map. Runtime authorization never reads permission tags;
# ``auth_finalize_capabilities`` expands these tokens into durable grants before
# a capability-only release starts. Games may extend this mapping.
AUTHORIZATION_PERMISSION_MIGRATION = {
    "helper": ("engine.help.manage",),
    "builder": ("bundle:world_builder", "engine.help.manage"),
    "admin": ("bundle:world_builder", "bundle:moderator", "engine.help.manage"),
    "developer": (
        "bundle:runtime_operator",
        "bundle:world_builder",
        "bundle:moderator",
        "engine.help.manage",
    ),
    "channel_banned": ("engine.channel.banned",),
    "page_banned": ("engine.message.banned",),
}
# Cross-process grant/policy mutations publish tiny generation counters through
# the shared Django cache. Active processes poll each touched key at most once
# per interval; production should use a shared Redis cache backend.
AUTHORIZATION_SHARED_INVALIDATION = True
AUTHORIZATION_GENERATION_POLL_SECONDS = 2.0
# Games using the async CM1 bridge may prewarm authorization state in a worker
# and require synchronous rule evaluation to consume only local snapshots.
# A read that misses the prewarm falls back to an inline query by default so a
# gap degrades to one slow evaluation instead of a player-visible error; the
# miss is counted as evennia_authorization_snapshot_miss_total. Set this True
# in CI to make every covered-path gap fail loudly instead.
AUTHORIZATION_OFFLOOP_SNAPSHOTS = False
AUTHORIZATION_SNAPSHOT_MISS_IS_ERROR = False
# Push-based authorization invalidation. When enabled, grant/suspension,
# scope-label, and policy mutations append (revision, namespace, ref,
# generation) to one durable Redis Stream and every authorization process
# applies them from its own persisted cursor, so decisions read local facts
# without TTL polling and cross-process changes land in milliseconds. A gap, a
# revision that advanced without an event, or a lost cursor reconciles by
# flushing local facts; a slow anti-entropy check bounds staleness as disaster
# recovery. Requires a shared Redis cache backend.
AUTHORIZATION_PUSH_INVALIDATION = False
AUTHORIZATION_INVALIDATION_REDIS_ALIAS = "default"
AUTHORIZATION_INVALIDATION_STREAM = "evennia:authz:invalidation"
AUTHORIZATION_INVALIDATION_REVISION_KEY = "evennia:authz:revision"
AUTHORIZATION_INVALIDATION_CURSOR_KEY = "evennia:authz:cursor"
# Cursor identity; empty derives "server"/"portal"/"standalone" from the
# running service so reloads resume the same stream position.
AUTHORIZATION_INVALIDATION_CONSUMER = ""
# Approximate stream trim; retention only needs to outlive a process restart
# because a trimmed-away event reconciles instead of silently going missing.
AUTHORIZATION_INVALIDATION_MAXLEN = 10000
AUTHORIZATION_INVALIDATION_READ_BLOCK_MS = 1000
AUTHORIZATION_INVALIDATION_RECONCILE_SECONDS = 5.0
# Log attribute flush batch sizes every N fires of the flush-attributes
# system (0 = off). Uses attribute_metrics.maybe_log_flush_metrics.
ATTRIBUTE_FLUSH_METRICS_EVERY_N_TICKS = 60
# Seconds between fires of the engine's flush-attributes system (the
# write-behind attribute flush, run by the system scheduler). Bounds
# cross-process Redis staleness to this window since the Redis L2 cache only
# republishes after a successful PG flush. 0 disables proactive flushing
# (the query barriers still guarantee read-your-writes).
ATTRIBUTE_FLUSH_INTERVAL = 60
# Log a warning when flush_all_dirty() reports pending dirty rows above this (0 = off).
ATTRIBUTE_FLUSH_PENDING_WARN_THRESHOLD = 0
# Graceful-shutdown tuning. On shutdown the system-scheduler driver is quiesced:
# it stops scheduling and drains in-flight system fires for up to
# SERVER_SHUTDOWN_DRAIN_TIMEOUT seconds (overrunning fires are cancelled) before
# the final attribute flush. SERVER_SHUTDOWN_EMERGENCY_TIMEOUT is the hard
# fallback that stops the reactor if the graceful path wedges; keep it
# comfortably larger than the drain window. A second interrupt stops immediately.
SERVER_SHUTDOWN_DRAIN_TIMEOUT = 5.0
SERVER_SHUTDOWN_EMERGENCY_TIMEOUT = 30.0
# Max number of due systems the system scheduler may START in a single 1 Hz tick.
# None = admit all (default). When set, due systems over the budget are left due
# (not dropped) and admitted on a later tick, ranked by workload class then how
# overdue they are, so latency-sensitive work wins and nothing starves.
SYSTEM_TICK_MAX_ADMISSIONS = None
# The system scheduler yields to the event loop between systems once this much wall
# time (ms) has passed since its last yield, so systems that come due together run
# as several short turns, not one long one. 0 runs every due system in one turn.
SYSTEM_TICK_SLICE_MS = 25
# The system scheduler times each turn of a system body (a stretch that runs on the reactor
# between two awaits; a plain body is one turn). A turn this many ms or longer logs a warning
# naming the system (0 = no line). At most one line for each system every
# SYSTEM_BODY_WARN_EVERY seconds (0 = every slow turn), saying how many went over since the last.
# The time of every turn also goes to the evennia_system_body_seconds histogram.
SYSTEM_BODY_WARN_MS = 100
SYSTEM_BODY_WARN_EVERY = 60
# Export engine metrics on the default Prometheus registry (/metrics via django-prometheus).
ENGINE_PROMETHEUS_METRICS_ENABLED = True
# --- Tier 1 performance (RP / command path) ---
# cmdhandler: cache location cmdset gathering between generation bumps.
LOCATION_CMDSET_CACHE_ENABLED = True
LOCATION_CMDSET_CACHE_MAXSIZE = 512
# lockhandler: per-caller ndb cache for Command lock checks (no pk).
# at_look: prefetch all attributes on target before return_appearance.
LOOK_ATTR_PREFETCH_ENABLED = True
# --- Tier 1D: command trace ---
# Run blocking I/O off the reactor via evennia.utils.defer (in_thread/background).
# Warn when a single reactor turn blocks longer than this (ms; 0 = disabled).
# Instruments blocking sites that should move off-reactor via evennia.utils.defer.
REACTOR_STALL_WARNING_MS = 200
# Garbage collection policy (evennia.utils.gc_policy). "managed" disables
# CPython's automatic collector after boot and collects the young generation from
# a game-loop timer, so no collection ever marks the whole heap while players
# wait; "default" leaves the interpreter's collector alone. Collection timing and
# the evennia_gc_pause_seconds histogram run under either policy.
ENGINE_GC_POLICY = "managed"
# Managed policy: collect the young generation once this many more objects have
# been allocated than freed (CPython's own default is 2000), checked every
# ENGINE_GC_INTERVAL_MS milliseconds.
ENGINE_GC_YOUNG_THRESHOLD = 2000
ENGINE_GC_INTERVAL_MS = 50
# Managed policy: freeze the boot heap after its one full collection, so modules
# and registries are never scanned again.
ENGINE_GC_FREEZE_AT_START = True
# Managed policy: a full collection ("deep clean") reclaims cycles that outlived a
# young collection. Every instance the idmapper drops (evicted, or deleted) is one,
# so a policy that only collects the young generation leaks them. A deep clean runs:
#  - when the number of blocks the interpreter has allocated has grown
#    ENGINE_GC_RECLAIM_GROWTH_PERCENT percent since the last full collection
#    (0 = never), but by no more than ENGINE_GC_RECLAIM_GROWTH_MAX_BLOCKS blocks
#    (0 = no cap): a clean costs what the garbage it finds costs, about 1.8 us an
#    object and 2.5 blocks to an object on a production host, so on a large heap a
#    percentage alone makes every pause longer than the one before. A collection that
#    finds little (the growth was live data) doubles the growth the next one waits
#    for, up to eight times;
#  - on request (evennia.utils.gc_policy.request_reclaim), never closer than
#    ENGINE_GC_RECLAIM_MIN_INTERVAL seconds to the previous full collection;
#  - as a backstop, every ENGINE_GC_DEEP_CLEAN_INTERVAL seconds with no other full
#    collection (0 = never; with ENGINE_GC_REFREEZE, no other thaw, see below). The
#    backstop waits for a moment with no sessions connected and runs anyway once
#    ENGINE_GC_DEEP_CLEAN_MAX_DEFER seconds have passed since the last one.
ENGINE_GC_RECLAIM_GROWTH_PERCENT = 15
ENGINE_GC_RECLAIM_GROWTH_MAX_BLOCKS = 750000
ENGINE_GC_RECLAIM_MIN_INTERVAL = 300
ENGINE_GC_DEEP_CLEAN_INTERVAL = 21600
ENGINE_GC_DEEP_CLEAN_MAX_DEFER = 43200
# Managed policy: freeze the survivors of each deep clean, so the next one marks only
# what has been allocated since. A full pass costs 0.3 to 1.3 s on a production-sized
# heap, and nearly all of that is live objects that were there last time too. A frozen
# cycle is never freed, so the two backstop cleans (reasons "scheduled" and "overdue")
# thaw the permanent generation first, collect everything, and freeze again: a cycle
# that was alive when frozen and has died since is freed at the next backstop, not
# never. With this on, the backstop's interval is counted from the last thaw, not from
# any full collection: growth cleans can come every half hour, and a clock they restart
# never runs. Leave off if the idmapper evicts often (a small IDMAPPER_CACHE_MAXSIZE),
# since every evicted instance that was frozen waits for a backstop.
ENGINE_GC_REFREEZE = False
# With ENGINE_GC_REFREEZE: freeze the survivors of a clean only once the interpreter's
# allocated blocks have grown by this many since the last freeze (about 2.5 blocks to an
# object). Freezing after every clean freezes whatever is alive at that moment, including
# cycles that die a minute later, and those stay until a thaw. Waiting keeps the cleans in
# between marking a bounded set of recent survivors (250000 blocks is about 100,000 objects
# and 50 to 100 ms) and lets a short-lived cycle be freed by the next clean. The backstop
# thaw always freezes. 0 = after every clean.
ENGINE_GC_REFREEZE_GROWTH_BLOCKS = 0
# With ENGINE_GC_REFREEZE: bring the thaw forward, to the next moment with no sessions
# connected, once the blocks held right after a clean (evennia_gc_blocks_floor) have
# risen this many times above where the last thaw left them. A floor that climbs is live
# growth or frozen garbage, and a thaw tells the two apart. 0 (or 1) = by schedule only.
ENGINE_GC_THAW_FLOOR_FACTOR = 1.5
# Name what a backstop clean freed: when above 0, the "scheduled" and "overdue" cleans
# log this many of the most common kinds of garbage and their counts. It costs a second
# full collection inside the same pause (about twice as long), so switch it on to learn
# what the garbage is, then switch it off. 0 = off.
ENGINE_GC_CENSUS_TOP = 0
# Log any single collection that pauses the process at least this long (ms; 0 = off).
ENGINE_GC_PAUSE_WARN_MS = 50
# Attach trace_id to each command for structured logs (evennia.utils.command_trace).
COMMAND_TRACE_ENABLED = True
# Diagnostic protocol record emitted after the complete CM1 input lifecycle.
# Disabled for ordinary clients; load environments opt in explicitly. The
# marker completes the session's single in-flight command, so a consumer must
# not pipeline input (see the contract at the emission site in
# evennia.utils.command_trace.command_trace_scope).
COMMAND_COMPLETION_MARKERS_ENABLED = False
# Log rule bodies that suspend a dispatch longer than this (ms; 0 = disabled).
# A suspended rule holds the command's completion marker open; use it to find
# which body owns a fixed per-command wait.
ACTION_SUSPENSION_WARN_MS = 0.0
# Log bridge dispatches slower than this, split into parse and dispatch (ms;
# 0 = disabled). Measures exactly the span the completion marker reports.
ACTION_DISPATCH_WARN_MS = 0.0
# --- Tier 1E: reload / startup scheduling ---
# Batch cached at_post_load() calls (entities per reactor turn).
AT_INIT_BATCH_SIZE = 50
# Seconds between at_post_load batches (0 = next reactor tick only).
AT_INIT_BATCH_DELAY = 0
# On @reload, defer the at_post_load burst to after portal session sync.
AT_INIT_DEFER_ON_RELOAD = True
# --- Tier 2: event bus, job queue, channel cache, Postgres ---
# Engine event bus (in-process listeners + optional Redis stream / Postgres rows).
EVENT_BUS_ENABLED = True
EVENT_BUS_BACKEND = "memory"  # memory | redis | postgres | both
EVENT_BUS_REDIS_ALIAS = "default"
EVENT_BUS_REDIS_STREAM = "evennia:events"
EVENT_BUS_REDIS_STREAM_MAXLEN = 100000
# Subjects always persisted to GameEvent when listed (moderation audit).
EVENT_BUS_PERSIST_SUBJECTS = frozenset()
# Whitelisted background jobs (type -> dotted callable taking one dict payload).
JOB_QUEUE_ENABLED = True
JOB_QUEUE_BACKEND = "redis"  # redis | postgres
JOB_QUEUE_REGISTRY = {}
JOB_QUEUE_REDIS_ALIAS = "default"
JOB_QUEUE_REDIS_KEY = "evennia:jobs:pending"
JOB_QUEUE_DRAIN_EVERY_N_TICKS = 10
JOB_QUEUE_DRAIN_MAX_JOBS = 5

######################################################################
# Engine console
######################################################################
# The staff-facing web surface at /console/ (the Django-admin successor).
#
# Console access is ONE capability, `engine.console.access`, because a console
# holder has a REPL on the running process: that is shell access by every
# definition that matters, and a fine-grained permission grid over it would
# imply a containment the REPL removes. Treat granting it as equivalent to
# adding an SSH key. `engine.console.moderation` is the single exception -- it
# admits a non-superuser moderator to the moderation panel and nothing else.
#
# The dangerous panels are therefore governed by DEPLOYMENT POLICY (these
# settings), not by who holds what. They default off and cannot be flipped
# from inside the console.
CONSOLE_ENABLED = True
# Modules exposing `register_panels(registry)`, mirroring SYSTEM_MODULES. A
# listed module that fails to import or registers nothing is a startup error.
CONSOLE_PANEL_MODULES = []
# Arbitrary Python executed in-process by a web request.
CONSOLE_REPL_ENABLED = False
# Read-only SQL with a statement timeout and a row cap.
CONSOLE_SQL_ENABLED = False
# Reload, reset, and shutdown of the running server.
CONSOLE_SERVER_CONTROL_ENABLED = False
# Audit retention. Rows recording a moderation decision or a break-glass grant
# are never pruned regardless of these windows: appeal evidence has to outlive
# any window, and investigation evidence is what an attacker most wants gone.
# Console sessions are shells, and the site-wide SESSION_COOKIE_AGE is a
# player-website default measured in weeks. These bound the console instead of
# logging every player out. See W1-console-security-review.md.
# Seconds of console inactivity after which a session is refused, not expired.
CONSOLE_IDLE_TIMEOUT = 1800
# Seconds a password re-entry stays valid before a dangerous action.
CONSOLE_REAUTH_WINDOW = 300
# Serve the console over a non-TLS connection. Deliberate, for localhost only.
CONSOLE_ALLOW_INSECURE = False
# Read-only SQL bounds.
CONSOLE_SQL_TIMEOUT_MS = 5000
CONSOLE_SQL_MAX_ROWS = 1000
CONSOLE_AUDIT_RETENTION_DAYS = 365
# Session watching. A watch relays both directions of one session's traffic to
# the operator who started it, unredacted, and expires on its own -- a watch
# nobody remembers to stop reads in the audit log as one deliberate act when it
# was really days of surveillance. Captured text is held in memory only and is
# never written to the database; the audit rows carry who watched whom and for
# how long, not what was said.
CONSOLE_WATCH_SECONDS = 1800
CONSOLE_WATCH_FRAMES = 500
CONSOLE_WATCH_LIMIT = 8
# REPL source text is the bulkiest audit content and the least often needed
# long-term, so it prunes on its own shorter window.
CONSOLE_AUDIT_REPL_RETENTION_DAYS = 90
# Redis SET index for channel subscribers (PG M2M remains source of truth).
CHANNEL_SUBSCRIBER_CACHE_ENABLED = True
CHANNEL_SUBSCRIBER_CACHE_ALIAS = "default"
# PostgreSQL connection defaults (apply via evennia.server.database_postgres.apply_postgres_engine_defaults).
ENGINE_DATABASE_CONN_MAX_AGE = 600
ENGINE_DATABASE_CONN_HEALTH_CHECKS = True
# Enable for PgBouncer transaction-pool deployments. The PostgreSQL settings
# helper then forces non-persistent connections and client-side cursor fetching.
ENGINE_DATABASE_TRANSACTION_POOLING = False
# Park closed PostgreSQL connections in a process-wide pool and reuse them, instead of
# opening a fresh connection (TCP connect, login, SET statements) for every command,
# callback and scheduled system that touches the database. A wrapper still closes at
# the end of its task, so no transaction ever leaks between tasks; only the physical
# connection is recycled. Applies to the engine's own backend, which
# apply_postgres_engine_defaults swaps in when this is on (see evennia.server.db_pool).
ENGINE_DATABASE_POOL = False
# Idle connections kept in the pool, and the longest any one connection lives from
# the moment it was opened (seconds), however often it is reused.
ENGINE_DATABASE_POOL_MAX_IDLE = 16
ENGINE_DATABASE_POOL_MAX_AGE = 1800
# Async ORM connections on the game loop must belong to a supervised runtime
# root. ``warn`` preserves third-party compatibility while exposing violations;
# use ``error`` in CI once a game has removed unmanaged task creation.
ENGINE_RUNTIME_UNMANAGED_DB_POLICY = "warn"
ENGINE_DATABASE_STATEMENT_TIMEOUT_MS = 30000
# Fallbacks for cmdset paths that fail to load. Note that if you change the path for your
# default cmdsets, you will also need to copy CMDSET_FALLBACKS after your change in your
# settings file for it to detect the change.
CMDSET_FALLBACKS = {
    CMDSET_CHARACTER: "evennia.commands.default.cmdset_character.CharacterCmdSet",
    CMDSET_ACCOUNT: "evennia.commands.default.cmdset_account.AccountCmdSet",
    CMDSET_SESSION: "evennia.commands.default.cmdset_session.SessionCmdSet",
    CMDSET_UNLOGGEDIN: "evennia.commands.default.cmdset_unloggedin.UnloggedinCmdSet",
}
# Parent class for all default commands. Changing this class will
# modify all default commands, so do so carefully.
#
# Switch / lhs-rhs parsing lives on ``Command.parse`` since
# ``6.0.0+underspire.5``. Account commands (``account.py``) explicitly
# subclass ``evennia.commands.command.AccountCommand`` for engine
# pre-parse caller normalisation. The ``MuxCommand`` /
# ``MuxAccountCommand`` classes were deleted in
# ``6.0.0+underspire.6`` — subclass ``Command`` or ``AccountCommand``
# directly.
COMMAND_DEFAULT_CLASS = "evennia.commands.command.Command"
# Command.arg_regex is a regular expression desribing how the arguments
# to the command must be structured for the command to match a given user
# input. By default the command-name should end with a space or / (since the
# default commands use Command.parse switch syntax `/switches`). Note that the extra \n
# is necessary for use with batchprocessor.
COMMAND_DEFAULT_ARG_REGEX = r"^[ /]|\n|$"
# By default, Command.msg will only send data to the Session calling
# the Command in the first place. If set, Command.msg will instead return
# data to all Sessions connected to the Account/Character associated with
# calling the Command. This may be more intuitive for users in certain
# multisession modes.
COMMAND_DEFAULT_MSG_ALL_SESSIONS = False
# Commands declare immutable authorization policies in code.

######################################################################
# Typeclasses and other paths
######################################################################

# These are paths that will be prefixed to the paths given if the
# immediately entered path fail to find a typeclass. It allows for
# shorter input strings. They must either base off the game directory
# or start from the evennia library.
TYPECLASS_PATHS = [
    "typeclasses",
    "evennia",
    "evennia.contrib",
    "evennia.contrib.game_systems",
    "evennia.contrib.base_systems",
    "evennia.contrib.full_systems",
    "evennia.contrib.tutorials",
    "evennia.contrib.utils",
]

# Typeclass for account objects (linked to a character) (fallback)
BASE_ACCOUNT_TYPECLASS = "typeclasses.accounts.Account"
# Typeclass and base for all objects (fallback)
BASE_OBJECT_TYPECLASS = "typeclasses.objects.Object"
# Typeclass for character objects linked to an account (fallback)
BASE_CHARACTER_TYPECLASS = "typeclasses.characters.Character"
# Typeclass for rooms (fallback)
BASE_ROOM_TYPECLASS = "typeclasses.rooms.Room"
# Typeclass for Exit objects (fallback).
BASE_EXIT_TYPECLASS = "typeclasses.exits.Exit"
# Typeclass for Channel (fallback).
BASE_CHANNEL_TYPECLASS = "typeclasses.channels.Channel"
# Typeclass for Scripts (fallback). Unlike the other BASE_*_TYPECLASS
# defaults (objects/characters/rooms/accounts), this points at an engine
# class rather than a game-dir path: a game may legitimately define zero
# script typeclasses, so the default must resolve even when
# `typeclasses/scripts.py` is absent. A game that adds behaviour to its own
# Script must set this explicitly.
BASE_SCRIPT_TYPECLASS = "evennia.scripts.scripts.DefaultScript"
# The default home location used for all objects. This is used as a
# fallback if an object's normal home location is deleted. Default
# is Limbo (#2).
DEFAULT_HOME = "#2"
# The start position for new characters. Default is Limbo (#2).
START_LOCATION = "#2"
# Lookups of Attributes, Tags, Nicks, Aliases can be aggressively
# cached to avoid repeated database hits. This often gives noticeable
# performance gains since they are called so often. Drawback is that
# if you are accessing the database from multiple processes (such as
# from a website -not- running Evennia's own webserver) data may go
# out of sync between the processes. Keep on unless you face such
# issues.
TYPECLASS_AGGRESSIVE_CACHE = True
# Attribute backend class path
ATTRIBUTE_BACKEND_CLASS = "evennia.typeclasses.jsonb_handler.JsonbAttributeBackend"
ATTRIBUTE_REDIS_CACHE_ENABLED = False
ATTRIBUTE_REDIS_CACHE_ALIAS = "attributes"
ATTRIBUTE_REDIS_CACHE_TTL = 3600
# These are fallbacks for BASE typeclasses failing to load. Usually needed only
# during doc building. The system expects these to *always* load correctly, so
# only modify if you are making fundamental changes to how objects/accounts
# work and know what you are doing
FALLBACK_ACCOUNT_TYPECLASS = "evennia.accounts.accounts.DefaultAccount"
FALLBACK_OBJECT_TYPECLASS = "evennia.objects.objects.DefaultObject"
FALLBACK_CHARACTER_TYPECLASS = "evennia.objects.objects.DefaultCharacter"
FALLBACK_ROOM_TYPECLASS = "evennia.objects.objects.DefaultRoom"
FALLBACK_EXIT_TYPECLASS = "evennia.objects.objects.DefaultExit"
FALLBACK_CHANNEL_TYPECLASS = "evennia.comms.comms.DefaultChannel"
FALLBACK_SCRIPT_TYPECLASS = "evennia.scripts.scripts.DefaultScript"


######################################################################
# Options and validators
######################################################################

# Options available on Accounts. Each such option is described by a
# class available from evennia.OPTION_CLASSES, in turn making use
# of validators from evennia.VALIDATOR_FUNCS to validate input when
# the user changes an option. The options are accessed through the
# `Account.options` handler.

# ("Description", 'Option Class name in evennia.OPTION_CLASS_MODULES', 'Default Value')

OPTIONS_ACCOUNT_DEFAULT = {
    "border_color": ("Headers, footers, table borders, etc.", "Color", "n"),
    "header_star_color": ("* inside Header lines.", "Color", "n"),
    "header_text_color": ("Text inside Header lines.", "Color", "w"),
    "header_fill": ("Fill for Header lines.", "Text", "="),
    "separator_star_color": ("* inside Separator lines.", "Color", "n"),
    "separator_text_color": ("Text inside Separator lines.", "Color", "w"),
    "separator_fill": ("Fill for Separator Lines.", "Text", "-"),
    "footer_star_color": ("* inside Footer lines.", "Color", "n"),
    "footer_text_color": ("Text inside Footer Lines.", "Color", "n"),
    "footer_fill": ("Fill for Footer Lines.", "Text", "="),
    "column_names_color": ("Table column header text.", "Color", "w"),
    "timezone": ("Timezone for dates.", "Timezone", "UTC"),
}
# Modules holding Option classes, responsible for serializing the option and
# calling validator functions on it. Same-named functions in modules added
# later in this list will override those added earlier.
OPTION_CLASS_MODULES = ["evennia.utils.optionclasses"]
# Module holding validator functions. These are used as a resource for
# validating options, but can also be used as input validators in general.
# Same-named functions in modules added later in this list will override those
# added earlier.
VALIDATOR_FUNC_MODULES = ["evennia.utils.validatorfuncs"]

######################################################################
# Batch processors
######################################################################

# Python path to a directory to be searched for batch scripts
# for the batch processors (.ev and/or .py files).
BASE_BATCHPROCESS_PATHS = [
    "world",
    "evennia.contrib",
    "evennia.contrib.tutorials",
]

######################################################################
# Game Time setup
######################################################################

# You don't actually have to use this, but it affects the routines in
# evennia.utils.gametime.py and allows for a convenient measure to
# determine the current in-game time. You can of course interpret
# "week", "month" etc as your own in-game time units as desired.

# The time factor dictates if the game world runs faster (timefactor>1)
# or slower (timefactor<1) than the real world.
TIME_FACTOR = 2.0
# The starting point of your game time (the epoch), in seconds.
# In Python a value of 0 means Jan 1 1970 (use negatives for earlier
# start date). This will affect the returns from the utils.gametime
# module. If None, the server's first start-time is used as the epoch.
TIME_GAME_EPOCH = None
# Normally, game time will only increase when the server runs. If this is True,
# game time will not pause when the server reloads or goes offline. This setting
# together with a time factor of 1 should keep the game in sync with
# the real time (add a different epoch to shift time)
TIME_IGNORE_DOWNTIMES = False

######################################################################
# Help system
######################################################################
# Help output from CmdHelp are wrapped in an EvMore call
# (excluding webclient with separate help popups). If continuous scroll
# is preferred, change 'HELP_MORE' to False. EvMORE uses CLIENT_DEFAULT_HEIGHT
HELP_MORE_ENABLED = True
# The help category of a command if not specified.
COMMAND_DEFAULT_HELP_CATEGORY = "general"
# The help category of a db or file-based help entry if not specified
DEFAULT_HELP_CATEGORY = "general"
# File-based help entries. These are modules containing dicts defining help
# entries. They can be used together with in-database entries created in-game.
FILE_HELP_ENTRY_MODULES = ["world.help_entries"]
# if topics listed in help should be clickable
# clickable links only work on clients that support MXP.
HELP_CLICKABLE_TOPICS = True
# When True, bare help mixes action-registry topics into the index (CM1 Phase 8).
# False = bare help lists file/DB topics only (player-facing docs written by staff).
HELP_INDEX_ACTIONS = False
# Staff (effective Builder+) also see an ACL-filtered command index on bare help.
HELP_INDEX_ACTIONS_FOR_STAFF = True
# Magic topic for staff command reference (e.g. ``help commands``).
HELP_COMMANDS_TOPIC = "commands"
# New @action classes omit themselves from help unless auto_help=True explicitly.
HELP_ACTIONS_DEFAULT_AUTO_HELP = False
# The Lunr search engine (used by help) excludes 'common' words from its search.
# This is not so good when those words are names of commands, like who or say;
# so we need to make sure to tell Lunr to not filter them out by adding them here
# (many are auto-added out of the box, this extends the list).
LUNR_STOP_WORD_FILTER_EXCEPTIONS = []

######################################################################
# FuncParser
#
# Strings parsed with the FuncParser can contain 'callables' on the
# form $funcname(args,kwargs), which will lead to actual Python functions
# being executed.
######################################################################
# This changes the start-symbol for the funcparser callable. Note that
# this will make a lot of documentation invalid and there may also be
# other unexpected side effects, so change with caution.
FUNCPARSER_START_CHAR = "$"
# The symbol to use to escape Func
FUNCPARSER_ESCAPE_CHAR = "\\"
# This is the global max nesting-level for nesting functions in
# the funcparser. This protects against infinite loops.
FUNCPARSER_MAX_NESTING = 20
# Activate funcparser for all outgoing strings. The current Session
# will be passed into the parser (used to be called inlinefuncs)
FUNCPARSER_PARSE_OUTGOING_MESSAGES_ENABLED = False
# Only functions defined globally (and not starting with '_') in
# these modules will be considered valid inlinefuncs. The list
# is loaded from left-to-right, same-named functions will overload
FUNCPARSER_OUTGOING_MESSAGES_MODULES = [
    "evennia.utils.funcparser",
    "server.conf.inlinefuncs",
]
# Prototype values are also parsed with FuncParser. These modules
# define which $func callables are available to use in prototypes.
FUNCPARSER_PROTOTYPE_PARSING_MODULES = [
    "evennia.prototypes.protfuncs",
    "server.conf.prototypefuncs",
]

######################################################################
# Global Scripts
######################################################################

# Global scripts declared here will be available through
# 'evennia.GLOBAL_SCRIPTS.key'. The scripts are storage-only typeclasses
# (no timer component); they survive a reload and are recreated
# automatically if deleted. Each entry must have the script key, whereas all
# other fields in the specification are optional. If 'typeclass' is not
# given, BASE_SCRIPT_TYPECLASS will be assumed. Note that if you change
# typeclass for the same key, a new Script will replace the old one on
# `evennia.GLOBAL_SCRIPTS`.
GLOBAL_SCRIPTS = {
    # 'key': {'typeclass': 'typeclass.path.here', 'desc': 'Example script'},
}

######################################################################
# Default Account setup and access
######################################################################

# Different Multisession modes allow a player (=account) to connect to the
# game simultaneously with multiple clients (=sessions).
#  0 - single session per account (if reconnecting, disconnect old session)
#  1 - multiple sessions per account, all sessions share output
#  2 - multiple sessions per account, one session allowed per puppet
#  3 - multiple sessions per account, multiple sessions per puppet (share output)
#      session getting the same data.
MULTISESSION_MODE = 0
# Whether we should create a character with the same name as the account when
# a new account is created. Together with AUTO_PUPPET_ON_LOGIN, this mimics
# a legacy MUD, where there is no difference between account and character.
AUTO_CREATE_CHARACTER_WITH_ACCOUNT = True
# Whether an account should auto-puppet the last puppeted puppet when logging in. This
# will only work if the session/puppet combination can be determined (usually
# MULTISESSION_MODE 0 or 1), otherwise, the player will end up OOC. Use
# MULTISESSION_MODE=0, AUTO_CREATE_CHARACTER_WITH_ACCOUNT=True and this value to
# mimic a legacy mud with minimal difference between Account and Character. Disable
# this and AUTO_PUPPET to get a chargen/character select screen on login.
AUTO_PUPPET_ON_LOGIN = True
# How many *different* characters an account can puppet *at the same time*. A value
# above 1 only makes a difference together with MULTISESSION_MODE > 1.
MAX_NR_SIMULTANEOUS_PUPPETS = 1
# The maximum number of characters allowed by be created by the default ooc
# char-creation command. This can be seen as how big of a 'stable' of characters
# an account can have (not how many you can puppet at the same time). Set to
# None for no limit.
MAX_NR_CHARACTERS = 1
# Default sizes for client window (in number of characters), if client
# is not supplying this on its own
CLIENT_DEFAULT_WIDTH = 78
# telnet standard height is 24; does anyone use such low-res displays anymore?
CLIENT_DEFAULT_HEIGHT = 45
# Set rate limits per-IP on account creations and login attempts. Set limits
# to None to disable.
CREATION_THROTTLE_LIMIT = 2
CREATION_THROTTLE_TIMEOUT = 10 * 60
LOGIN_THROTTLE_LIMIT = 5
LOGIN_THROTTLE_TIMEOUT = 5 * 60
# Certain characters, like html tags, line breaks and tabs are stripped
# from user input for commands using the `evennia.utils.strip_unsafe_input` helper
# since they can be exploitative. This list defines Account-level permissions
# (and higher) that bypass this stripping. It is used as a fallback if a
# specific list of perms are not given to the helper function.
INPUT_CLEANUP_BYPASS_CAPABILITIES = ["engine.world.build"]


######################################################################
# Guest accounts
######################################################################

# This enables guest logins, by default via "connect guest". Note that
# you need to edit your login screen to inform about this possibility.
GUEST_ENABLED = False
# Typeclass for guest account objects (linked to a character)
BASE_GUEST_TYPECLASS = "typeclasses.accounts.Guest"
# The permission given to guests
PERMISSION_GUEST_DEFAULT = "Guests"
# The default home location used for guests.
GUEST_HOME = DEFAULT_HOME
# The start position used for guest characters.
GUEST_START_LOCATION = START_LOCATION
# The naming convention used for creating new guest
# accounts/characters. The size of this list also determines how many
# guests may be on the game at once. The default is a maximum of nine
# guests, named Guest1 through Guest9.
GUEST_LIST = ["Guest" + str(s + 1) for s in range(9)]

######################################################################
# In-game Channels created from server start
######################################################################

# The mudinfo channel is a read-only channel used by Evennia to replay status
# messages, connection info etc to staff. The superuser will automatically be
# subscribed to this channel. If set to None, the channel is disabled and
# status messages will only be logged (not recommended).
CHANNEL_MUDINFO = {
    "key": "MudInfo",
    "aliases": "",
    "desc": "Connection log",
    "policies": {
        "control": {
            "schema": "auth.policy.v1",
            "type": "capability",
            "capability": "engine.channel.control",
        },
        "listen": {
            "schema": "auth.policy.v1",
            "type": "capability",
            "capability": "engine.channel.listen",
        },
        "send": {"schema": "auth.policy.v1", "type": "never"},
    },
}
# Optional channel (same form as CHANNEL_MUDINFO) that will receive connection
# messages like ("<account> has (dis)connected"). While the MudInfo channel
# will also receieve this info, this channel is meant for non-staffers. If
# None, this information will only be logged.
CHANNEL_CONNECTINFO = None
# New accounts will auto-sub to the default channels given below (but they can
# unsub at any time). Traditionally, at least 'public' should exist. Authorization
# policies are serialized so settings remain plain data. Entries will be (re)created
# on the next reload, but removing or updating a same-key
# channel from this list will NOT automatically change/remove it in the game,
# that needs to be done manually. Note: To create other, non-auto-subbed
# channels, create them manually in server/conf/at_initial_setup.py.
DEFAULT_CHANNELS = [
    {
        "key": "Public",
        "aliases": ("pub",),
        "desc": "Public discussion",
        "policies": {
            "control": {
                "schema": "auth.policy.v1",
                "type": "capability",
                "capability": "engine.channel.control",
            },
            "listen": {"schema": "auth.policy.v1", "type": "always"},
            "send": {"schema": "auth.policy.v1", "type": "always"},
        },
    }
]

######################################################################
# External Connections
######################################################################

# Note: You do *not* have to make your MUD open to
# the public to use the external connections, they
# operate as long as you have an internet connection,
# just like stand-alone chat clients.

# The Evennia Game Index is a dynamic listing of Evennia games. You can add your game
# to this list also if it is in closed pre-alpha development.
GAME_INDEX_ENABLED = False
# This dict
GAME_INDEX_LISTING = {
    "game_name": "Mygame",  # usually SERVERNAME
    "game_status": "pre-alpha",  # pre-alpha, alpha, beta or launched
    "short_description": "",  # could be GAME_SLOGAN
    "long_description": "",
    "listing_contact": "",  # email
    "telnet_hostname": "",  # mygame.com
    "telnet_port": "",  # 1234
    "game_website": "",  # http://mygame.com
    "web_client_url": "",  # http://mygame.com/webclient
}
# Evennia can connect to external IRC channels and
# echo what is said on the channel to IRC and vice
# versa. Obs - make sure the IRC network allows bots.
# When enabled, command @irc2chan will be available in-game
# IRC requires that you have twisted.words installed.
IRC_ENABLED = False
# RSS allows to connect RSS feeds (from forum updates, blogs etc) to
# an in-game channel. The channel will be updated when the rss feed
# updates. Use @rss2chan in game to connect if this setting is
# active. OBS: RSS support requires the python-feedparser package to
# be installed (through package manager or from the website
# http://code.google.com/p/feedparser/)
RSS_ENABLED = False
RSS_UPDATE_INTERVAL = 60 * 10  # 10 minutes
# Grapevine (grapevine.haus) is a network for listing MUDs as well as allow
# users of said MUDs to communicate with each other on shared channels. To use,
# your game must first be registered by logging in and creating a game entry at
# https://grapevine.haus. Evennia links grapevine channels to in-game channels
# with the @grapevine2chan command, available once this flag is set
# Grapevine requires installing the pyopenssl library (pip install pyopenssl)
GRAPEVINE_ENABLED = False
# Grapevine channels to allow connection to. See https://grapevine.haus/chat
# for the available channels. Only channels in this list can be linked to in-game
# channels later.
GRAPEVINE_CHANNELS = ["gossip", "testing"]
# Grapevine authentication. Register your game at https://grapevine.haus to get
# them. These are secret and should thus be overridden in secret_settings file
GRAPEVINE_CLIENT_ID = ""
GRAPEVINE_CLIENT_SECRET = ""
# Discord (discord.com) is a popular communication service for many, especially
# for game communities. Evennia's channels can be connected to Discord channels
# and relay messages between Evennia and Discord. To use, you will need to create
# your own Discord application and bot.
# Discord also requires installing the pyopenssl library.
# Full step-by-step instructions are available in the official Evennia documentation.
DISCORD_ENABLED = False
# The Intents bitmask required by Discord bots to request particular API permissions.
# By default, this includes the basic guild status and message read/write flags.
DISCORD_BOT_INTENTS = 105985
# The authentication token for the Discord bot. This should be kept secret and
# put in your secret_settings file.
DISCORD_BOT_TOKEN = None
# The account typeclass which the Evennia-side Discord relay bot will use.
DISCORD_BOT_CLASS = "evennia.accounts.bots.DiscordBot"
# Unified ticket system: open a Discord thread per ticket and mirror the
# conversation. Requires DISCORD_TICKET_PARENT_CHANNEL_ID (the parent channel
# threads are created under) and the send_create_thread portal outputfunc.
DISCORD_TICKET_THREADS = False
DISCORD_TICKET_PARENT_CHANNEL_ID = None
# Admin-only ticket kinds (e.g. report) use this parent when set.
DISCORD_TICKET_ADMIN_PARENT_CHANNEL_ID = None
# Orphan thread recovery: retry thread creation after this many minutes.
TICKET_DISCORD_ORPHAN_MINS = 2
TICKET_DISCORD_MAX_ATTEMPTS = 5

######################################################################
# Django web features
######################################################################

# While DEBUG is False, show a regular server error page on the web
# stuff, email the traceback to the people in the ADMINS tuple
# below. If True, show a detailed traceback for the web
# browser to display. Note however that this will leak memory when
# active, so make sure to turn it off for a production server!
DEBUG = False
# Emails are sent to these people if the above DEBUG value is False. If you'd
# rather prefer nobody receives emails, leave this commented out or empty.
ADMINS = ()  # 'Your Name', 'your_email@domain.com'),)
# These guys get broken link notifications when SEND_BROKEN_LINK_EMAILS is True.
MANAGERS = ADMINS
# This is a public point of contact for players or the public to contact
# a staff member or administrator of the site. It is publicly posted.
STAFF_CONTACT_EMAIL = None
# If using Sites/Pages from the web admin, this value must be set to the
# database-id of the Site (domain) we want to use with this game's Pages.
SITE_ID = 1
# The age for sessions.
# Default: 1209600 (2 weeks, in seconds)
SESSION_COOKIE_AGE = 1209600
# Session cookie domain
# Default: None
SESSION_COOKIE_DOMAIN = None
# The name of the cookie to use for sessions.
# Default: 'sessionid'
SESSION_COOKIE_NAME = "sessionid"
# Should the session expire when the browser closes?
# Default: False
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
# If you set this to False, Django will make some optimizations so as not
# to load the internationalization machinery.
USE_I18N = False

# Where to find locales (no need to change this, most likely)
LOCALE_PATHS = [os.path.join(EVENNIA_DIR, "locale/")]
# How to display time stamps in e.g. the admin
SHORT_DATETIME_FORMAT = "Y-m-d H:i:s.u"
DATETIME_FORMAT = "Y-m-d H:i:s"  # ISO 8601 but without T and timezone
# This should be turned off unless you want to do tests with Django's
# development webserver (normally Evennia runs its own server)
SERVE_MEDIA = False
# The master urlconf file that contains all of the sub-branches to the
# applications. Change this to add your own URLs to the website.
ROOT_URLCONF = "web.urls"
# ASGI application, the async counterpart to the WSGI path. Used once the web
# layer is served over ASGI (uvicorn/hypercorn) instead of Twisted-WSGI.
ASGI_APPLICATION = "evennia.server.asgi.application"
# Where users are redirected after logging in via contrib.auth.login.
LOGIN_REDIRECT_URL = "/"
# Where to redirect users when using the @login_required decorator.
LOGIN_URL = reverse_lazy("login")
# Where to redirect users who wish to logout.
LOGOUT_URL = reverse_lazy("logout")
# URL that handles the media served from MEDIA_ROOT.
# Example: "http://media.lawrence.com"
MEDIA_URL = "/media/"
# Absolute path to the directory that holds file uploads from web apps.
MEDIA_ROOT = os.path.join(GAME_DIR, "server", ".media")
# URL prefix for admin media -- CSS, JavaScript and images. Make sure
# to use a trailing slash. Admin-related files are searched under STATIC_URL/admin.
STATIC_URL = "/static/"
# Absolute path to directory where the static data will be gathered into to be
# served by webserver.
STATIC_ROOT = os.path.join(GAME_DIR, "server", ".static")
# Location of static data to overload the defaults from
# evennia/web/static.
STATICFILES_DIRS = [os.path.join(GAME_DIR, "web", "static")]
# Patterns of files in the static directories. Used here to make sure that
# its readme file is preserved but unused.
STATICFILES_IGNORE_PATTERNS = ["README.md"]
# The name of the currently selected web template. This corresponds to the
# directory names shown in the templates directory.
WEBSITE_TEMPLATE = "website"
WEBCLIENT_TEMPLATE = "webclient"
# We setup the location of the website template as well as the admin site.
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            os.path.join(GAME_DIR, "web", "templates"),
            os.path.join(GAME_DIR, "web", "templates", WEBSITE_TEMPLATE),
            os.path.join(GAME_DIR, "web", "templates", WEBCLIENT_TEMPLATE),
            os.path.join(EVENNIA_DIR, "web", "templates"),
            os.path.join(EVENNIA_DIR, "web", "templates", WEBSITE_TEMPLATE),
            os.path.join(EVENNIA_DIR, "web", "templates", WEBCLIENT_TEMPLATE),
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.i18n",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.template.context_processors.media",
                "django.template.context_processors.debug",
                "django.contrib.messages.context_processors.messages",
                "sekizai.context_processors.sekizai",
                "evennia.web.utils.general_context.general_context",
            ],
            # While true, show "pretty" error messages for template syntax errors.
            "debug": DEBUG,
        },
    }
]
# Django cache settings
# https://docs.djangoproject.com/en/4.1/topics/cache/#setting-up-the-cache
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    },
    "throttle": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "TIMEOUT": 60 * 5,
        "OPTIONS": {"MAX_ENTRIES": 2000},
    },
}
# MiddleWare are semi-transparent extensions to Django's functionality.
# see http://www.djangoproject.com/documentation/middleware/ for a more detailed
# explanation.
MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",  # 1.4?
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.admindocs.middleware.XViewMiddleware",
    "django.contrib.flatpages.middleware.FlatpageFallbackMiddleware",
    "evennia.web.utils.middleware.OriginIpMiddleware",
    "evennia.web.utils.middleware.SharedLoginMiddleware",
]

# A list of Django apps (see INSTALLED_APPS) that will be listed first (if present)
# in the Django web Admin page.
DJANGO_ADMIN_APP_ORDER = [
    "accounts",
    "objects",
    "scripts",
    "comms",
    "help",
    "typeclasses",
    "server",
    "sites",
    "flatpages",
    "auth",
]

# The following apps will be excluded from the Django web Admin page.
DJANGO_ADMIN_APP_EXCLUDE = list()

######################################################################
# Evennia components
######################################################################

# Global and Evennia-specific apps. This ties everything together so we can
# refer to app models and perform DB syncs.
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.admindocs",
    "django.contrib.flatpages",
    "django.contrib.sites",
    "django.contrib.staticfiles",
    "evennia.web.utils.adminsite.EvenniaAdminApp",  # replaces django.contrib.admin
    "django.contrib.messages",
    "rest_framework",
    "django_filters",
    "sekizai",
    "evennia.utils.idmapper",
    "evennia.server",
    "evennia.typeclasses",
    "evennia.accounts",
    "evennia.objects",
    "evennia.comms",
    "evennia.help",
    "evennia.scripts",
    "evennia.console",
    "evennia.web",
]
# The user profile extends the User object with more functionality;
# This should usually not be changed.
AUTH_USER_MODEL = "accounts.AccountDB"

# Password validation plugins
# https://docs.djangoproject.com/en/4.1/ref/settings/#auth-password-validators
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Username validation plugins
AUTH_USERNAME_VALIDATORS = [
    {"NAME": "django.contrib.auth.validators.ASCIIUsernameValidator"},
    {
        "NAME": "django.core.validators.MinLengthValidator",
        "OPTIONS": {"limit_value": 3},
    },
    {
        "NAME": "django.core.validators.MaxLengthValidator",
        "OPTIONS": {"limit_value": 30},
    },
    {"NAME": "evennia.server.validators.EvenniaUsernameAvailabilityValidator"},
]

# Use a custom test runner that just tests Evennia-specific apps.
TEST_RUNNER = "evennia.server.tests.testrunner.EvenniaTestSuiteRunner"

# Messages and Bootstrap don't classify events the same way; this setting maps
# messages.error() to Bootstrap 'danger' classes.
MESSAGE_TAGS = {messages.ERROR: "danger"}

# Django REST Framework settings
REST_FRAMEWORK = {
    # django_filters allows you to specify search fields for models in an API View
    "DEFAULT_FILTER_BACKENDS": ("django_filters.rest_framework.DjangoFilterBackend",),
    # whether to paginate results and how many per page
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.LimitOffsetPagination",
    "PAGE_SIZE": 25,
    # require logged in users to call API so that access checks can work on them
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    # These are the different ways people can authenticate for API requests - via
    # session or with user/password. Other ways are possible, such as via tokens
    # or oauth, but require additional dependencies.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.BasicAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    # default permission checks used by the EvenniaPermission class
    "CREATE_CAPABILITY": "engine.object.create",
    "LIST_CAPABILITY": "engine.object.examine",
    "VIEW_OPERATIONS": ["examine"],
    "DESTROY_OPERATIONS": ["delete"],
    "UPDATE_OPERATIONS": ["control", "edit"],
    # No throttle class set by default. Setting one also requires a cache backend to be specified.
}

# To enable the REST api, turn this to True
REST_API_ENABLED = False

######################################################################
# Networking Replaceables
######################################################################
# This allows for replacing the very core of the infrastructure holding Evennia
# together with your own variations. You should usually never have to touch
# this, and if so, you really need to know what you are doing.

# The primary Twisted Services used to start up Evennia.
EVENNIA_SERVER_SERVICE_CLASS = "evennia.server.service.EvenniaServerService"
EVENNIA_PORTAL_SERVICE_CLASS = "evennia.server.portal.service.EvenniaPortalService"

# The Base Session Class is used as a parent class for all Protocols such as
# Telnet and SSH.) Changing this could be really dangerous. It will cascade
# to tons of classes. You generally shouldn't need to touch protocols.
BASE_SESSION_CLASS = "evennia.server.session.Session"

# Telnet Protocol inherits from whatever above BASE_SESSION_CLASS is specified.
# It is used for all telnet connections, and is also inherited by the SSL Protocol
# (which is just TLS + Telnet).
TELNET_PROTOCOL_CLASS = "evennia.server.portal.telnet.TelnetProtocol"
SSL_PROTOCOL_CLASS = "evennia.server.portal.telnet_ssl.SSLProtocol"

# Websocket Client Protocol. This inherits from BASE_SESSION_CLASS. It is used
# for all webclient connections.
WEBSOCKET_PROTOCOL_CLASS = "evennia.server.portal.webclient.WebSocketClient"

# Protocol for the SSH interface (asyncssh session class on the asyncio loop).
SSH_PROTOCOL_CLASS = "evennia.server.portal.ssh_asyncio.AsyncioSSHSession"

# Server-side session class used. This will inherit from BASE_SESSION_CLASS.
# This one isn't as dangerous to replace.
SERVER_SESSION_CLASS = "evennia.server.serversession.ServerSession"

# The Server SessionHandler manages all ServerSessions, handling logins,
# ensuring the login process happens smoothly, handling expected and
# unexpected disconnects. You shouldn't need to touch it, but you can.
# Replace it to implement altered game logic.
SERVER_SESSION_HANDLER_CLASS = "evennia.server.sessionhandler.ServerSessionHandler"

# The Portal SessionHandler manages all incoming connections regardless of
# the protocol in use. It is responsible for keeping them going and informing
# the Server Session Handler of the connections and synchronizing them across the
# AMP connection. You shouldn't ever need to change this. But you can.
PORTAL_SESSION_HANDLER_CLASS = "evennia.server.portal.portalsessionhandler.PortalSessionHandler"


# These are members / properties / attributes kept on both Server and
# Portal Sessions. They are sync'd at various points, such as logins and
# reloads. If you add to this, you may need to adjust the class __init__
# so the additions have somewhere to go. These must be simple things that
# can be pickled - stuff you could serialize to JSON is best.
SESSION_SYNC_ATTRS = (
    "protocol_key",
    "address",
    "suid",
    "sessid",
    "uid",
    "csessid",
    "uname",
    "logged_in",
    "bid",
    "conn_time",
    "cmd_last",
    "cmd_last_visible",
    "cmd_total",
    "protocol_flags",
    "server_data",
    "cmdset_storage_string",
)

# The following are used for the communications between the Portal and Server.
# Very dragons territory.
AMP_SERVER_PROTOCOL_CLASS = "evennia.server.portal.amp_server.AMPServerProtocol"

# don't change this manually, it can be checked from code to know if
# being run from a unit test (set by the evennia.utils.test_resources.BaseEvenniaTest
# and BaseEvenniaTestCase unit testing parents)
TEST_ENVIRONMENT = False

######################################################################
# Django extensions
######################################################################

# Django extesions are useful third-party tools that are not
# always included in the default django distro.
try:
    import django_extensions  # noqa

    INSTALLED_APPS += ["django_extensions"]
except ImportError:
    # Django extensions are not installed in all distros.
    pass

#######################################################################
# SECRET_KEY
#######################################################################
# This is the signing key for the cookies generated by Evennia's
# web interface.
#
# It is a fallback for the SECRET_KEY setting in settings.py, which
# is randomly seeded when settings.py is first created. If copying
# from here, make sure to change it!
SECRET_KEY = "changeme!(*#&*($&*(#*(&SDFKJJKLS*(@#KJAS"
