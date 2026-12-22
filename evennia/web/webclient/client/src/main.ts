import { mount } from "svelte";
import App from "./App.svelte";
import "./styles/glyph-fallback.css";
import "./styles/themes.css";
import "./styles/shell.css";
import "./styles/ansi-palette.css";
import { connection } from "./lib/evennia.svelte";
import { session } from "./lib/session.svelte";
import { scene } from "./lib/scene.svelte";
import { puppets } from "./lib/puppets.svelte";
import { settings } from "./lib/settings.svelte";
import { commands } from "./lib/commands.svelte";
import { macros } from "./lib/macros.svelte";
import { triggers } from "./lib/triggers.svelte";
import { keybinds } from "./lib/keybinds.svelte";
import { panelPrefs } from "./lib/panelPrefs.svelte";
import { routing } from "./lib/routing.svelte";
import { chat } from "./lib/chat.svelte";
import { tickets } from "./lib/tickets.svelte";
import { toasts } from "./lib/toasts.svelte";
import { notify } from "./lib/notify.svelte";
import { renderNodeHtml } from "./lib/render";
import { media } from "./lib/media.svelte";
import { ui } from "./lib/ui.svelte";
import { dock } from "./lib/dock.svelte";
import { pageSize } from "./lib/iframePanels";
import { createLegacyEmitter } from "./lib/legacy-emitter";
import { compose } from "./lib/compose.svelte";
import { lexicon } from "./lib/lexicon.svelte";
import type { OobEvent } from "./lib/oob-events";
import { announcer } from "./lib/announce.svelte";
import { renderBody, renderSender } from "./lib/markup";
import { logview } from "./lib/logview.svelte";
import { screenSize } from "./lib/screensize";
import { help } from "./lib/help.svelte";
import { lore } from "./lib/lore.svelte";
import { activity } from "./lib/activity.svelte";
import { handshake, loggedIn, loggedOut, roleArrived } from "./lib/accountSession";
import { savedLog } from "./lib/savedlog.svelte";
import { screens } from "./lib/screens.svelte";
import { fight } from "./lib/fight.svelte";

const OOB_TRACE_KEY = "underspire.trace.oob";

// The account the Portal says the browser is signed in as: an id, null for a
// browser that is not signed in, and undefined from a Portal that does not say.
function accountOf(env: Record<string, any>): number | null | undefined {
  if (!("account" in env)) return undefined;
  const id = env.account;
  return typeof id === "number" && Number.isInteger(id) && id > 0 ? id : null;
}

function oobTrace(event: string, detail?: unknown): void {
  try {
    if (localStorage.getItem(OOB_TRACE_KEY) === "1") {
      console.debug("[oob]", event, detail ?? "");
    }
  } catch {
    /* ignore */
  }
}

// Legacy global API so in-game MXP links (`<a onclick="Evennia.msg(...)">`) and
// any code expecting the classic global route to the live socket.
const legacyEmitter = createLegacyEmitter();
(window as any).Evennia = {
  msg: (cmdname: string, args: any[] = [], kwargs: Record<string, any> = {}) =>
    connection.legacyMsg(cmdname, args, kwargs),
  emitter: legacyEmitter,
};

// MXP command links are <a id="mxplink" href="#" onclick="Evennia.msg(...)">.
// The onclick fires the command; stop the "#" from scrolling the page.
document.addEventListener("click", (e) => {
  const a = (e.target as HTMLElement)?.closest?.("a#mxplink");
  if (a) e.preventDefault();
});

// Apply persisted theme + CRT settings to <html> before the shell mounts; load
// command history + macros.
settings.init();
commands.init();
macros.init();
triggers.init();
lore.init();
keybinds.init();
panelPrefs.init();
routing.init();
// A route turned to MOVE retroactively claims lines already on screen.
routing.setOnSync((fresh) => session.pruneMoved(fresh));
notify.init();
compose.init();
// The preview is an RPC, not a command line: a line would be taken as the
// answer to an open prompt or menu, and count as an act of the character.
compose.setPreviewRequest((req) => connection.request("compose", "compose_preview", req));
// A ticket toast opens its panel; the dock imports the chat store, so the
// store is handed the opener rather than importing the dock.
chat.setPanelOpener((view) => dock.openView(view));
activity.connect((ns, action, data) => connection.request(ns, action, data), (entries) => puppets.setManifest(entries));
// A game's terminal screen: the store holds the screens, the dock shows their panels.
screens.connect({
  send: (action, kwargs) => connection.sendOobRaw(action, [], kwargs, "screen"),
  openPanel: (spec) => dock.openScreen(spec.id, spec.title, spec.size),
  closePanel: (id) => dock.closeScreen(id),
  say: (text) => announcer.now(text),
});

// Speak new output. A category the player filtered out of the log is muted
// here too, so the log's filter chips double as speech filters. The echo of
// the player's own command is not read back to them.
session.onLine((line) => {
  // The player's own command echo is not news.
  if (line.type !== "echo") notify.activity();
  if (settings.speakOutput && line.type !== "media" && line.type !== "echo" && logview.filters[line.cat]) {
    announcer.say(line.text);
  }
});

// Channel echo: telnet shows channel traffic in the one stream, and the shell
// used to keep it in the Channels panel only, where a screen reader never
// heard it. Muted channels stay quiet here as they do there. With echo off, a
// speak line typed in the terminal still shows its own channel line there.
function echoChannel(kw: Record<string, any>): void {
  const key = String(kw.channel ?? "");
  if (!key || chat.muted[key]) return;
  if (!chat.takeEcho(key, !!kw.own) && !settings.channelEcho) return;
  const name = chat.channels.find((c) => c.key === key)?.name ?? key;
  const sender = renderSender(kw.sender_html, kw.sender);
  const body = renderBody(kw.html, kw.text);
  session.append(`<span class="chan-echo">${renderSender(undefined, `[${name}]`)}</span> ${sender}: ${body}`, "channel");
}

// Direct-message-ish kinds that deserve an attention ping when unfocused.
const TELL_KINDS = new Set(["tell", "whisper", "page", "say_to"]);

// Azaban protocol: typed envelopes. `text`/`prompt` carry server-rendered HTML
// (parse_html); the palette CSS colours the classes. `render` carries structured
// RenderNodes - we render each node's html and make its character refs clickable.

connection.on("text", (env) => {
  const kind = env.kind ?? "text";
  session.append(String(env.html ?? ""), kind, connection.frameTime(env));
  if (TELL_KINDS.has(String(kind).toLowerCase())) {
    notify.ping("New message", session.lines[session.lines.length - 1]?.text ?? "");
  }
});

connection.on("prompt", (env) => {
  session.setPrompt(String(env.html ?? ""));
});

connection.on("render", (env) => {
  // Be tolerant of the payload shape: a list of nodes, or a single node.
  const nodes = Array.isArray(env.nodes) ? env.nodes : env.nodes ? [env.nodes] : [];
  const at = connection.frameTime(env);
  for (const node of nodes) {
    if (node) session.append(renderNodeHtml(node), node.msg_type ?? "text", at);
  }
});

// Scene-model deltas keep the room panel in sync (reactive, off the log).
connection.on("patch", (env) => {
  scene.apply(env.target, env.ops ?? [], env.meta ?? {});
  puppets.apply(env);
});

// The typed endpoint, not `@sync_puppet_scene`: a command line goes through the
// parser and the shared command-rate budget to reach the same code. A failed
// request has to clear the feed's in-flight flag, or a throttled or refused
// resync leaves that terminal showing a spinner forever.
puppets.setResyncRequester((npcId) => {
  connection
    .request("puppets", "puppet_resync", { npc_id: npcId })
    .catch(() => puppets.resyncFailed(npcId));
});

function refreshPuppetManifest() {
  connection
    .request("puppets", "puppet_manifest")
    .then((reply: any) => puppets.setManifest(reply?.puppets ?? []))
    .catch(() => {
      /* non-staff / offline: no roster */
    });
}

// Scene, room BGM and RP fields are re-pushed server-side from the `hello`
// handshake (see the game's azaban_hello), so connecting costs no extra round
// trip here — the manifest is the one thing only the client knows it wants.
// The terminal's size in characters, measured by the game log and reported
// through the stock client_options inputfunc, as telnet's NAWS is. Server-side
// layout (help, tables, headers, paging) then fits the window it lands in.
screenSize.connect((grid) =>
  connection.sendOobRaw("client_options", [], { screenwidth: grid.cols, screenheight: grid.rows }),
);

// A resumed session is replayed what it missed, from a bounded window. When the
// window had already moved past some of it, say so rather than leave a silent
// hole in the log.
connection.on("hello", (env) => {
  handshake(env.resumed === true, accountOf(env));
  if (env.gap === true) {
    session.append(
      `<span class="conn-note">Some output was lost while you were disconnected.</span>`,
      "system",
    );
  }
});

connection.on("connection_open", () => {
  void activity.ensureSubscribed();
  // A game's screen is a live view the Portal does not replay: draw each one again.
  screens.resync();
  refreshPuppetManifest();
  // The lean ticket protocol is a session flag, so every connection asks again.
  void tickets.hello();
  // Screen size is a session flag, so a new connection starts without one.
  screenSize.resend();
  // The session flag starts off on every connection, and the settings store's
  // own send runs before the socket is open, so it is dropped. Only "on" is
  // sent: off must not undo a player's saved @option screenreader.
  if (settings.screenreader) {
    connection.sendOobRaw("webclient_options", [], { SCREENREADER: true });
  }
  // Where help goes is a session flag too: the panel, or the log.
  help.sendPreference(settings.helpInPanel);
  // So is the combat prompt. The game answers with the fight as it stands.
  fight.sendPreference(settings.combatPrompt);
  // The game's lore words, which light up in the log as lines land. Asked on every
  // connect: the game may have changed them while this tab was away.
  void lore.load();
});

// Every name this file routes on must exist in the server's event catalog.
// `is` narrows the literal to OobEvent, so a typo or a server-side rename fails
// the build here instead of silently routing nothing at runtime. Regenerate the
// catalog with `python -m evennia.server.protocol.gen_ts` after adding an event.
const is = (event: string, name: OobEvent) => event === name;

// Typed OOB events - routed by name. Channel/chat events feed the chat store;
// other events can register here as consumers land.
connection.on("oob", (env) => {
  const event = String(env.event ?? "");
  // A game's screen is the busiest thing here, so it goes first.
  if (is(event, "screen_frame")) {
    const kw = env.kwargs ?? {};
    screens.frame(String(kw.id ?? ""), kw.data);
    return;
  }
  if (is(event, "screen_end")) {
    screens.end(env.kwargs);
    return;
  }
  if (is(event, "fight_prompt")) {
    fight.show(env.kwargs);
    return;
  }
  if (is(event, "activity_role")) {
    activity.setRole(env.kwargs as any);
    return;
  }
  if (is(event, "activity_batch")) {
    activity.batch(env.kwargs as any);
    return;
  }
  if (is(event, "logged_in")) loggedIn();
  if (event.startsWith("channel_") || is(event, "channels_list") || event.startsWith("ticket_")) {
    chat.handleOob(event, env.args ?? [], env.kwargs ?? {});
    if (is(event, "ticket_role")) roleArrived();
    if (is(event, "channel_msg")) {
      echoChannel(env.kwargs ?? {});
      const key = String(env.kwargs?.channel ?? "");
      if (key && !chat.muted[key]) notify.activity();
    }
    // A thread only arrives because the player asked for one (@ticket, or a
    // click in a ticket list): bring the Assist panel forward.
    if (is(event, "ticket_thread")) dock.openView("assist");
  } else if (is(event, "ui_component")) {
    const comp = Array.isArray(env.args) ? env.args[0] : env.args;
    // A terminal screen has a panel of its own; every other component is a card.
    if (comp?.type === "screen") screens.open(comp);
    else if (comp) ui.set(comp);
  } else if (is(event, "ui_remove")) {
    const id = (Array.isArray(env.args) ? env.args[0] : env.args)?.id;
    if (id) {
      ui.remove(String(id));
      screens.close(String(id));
    }
  } else if (is(event, "web_panel")) {
    // Fold a magic-link page into the shell: open its URL in a floating iframe.
    // The iframe carries the shared Django session, so no token is required.
    const spec = (Array.isArray(env.args) ? env.args[0] : env.args) ?? env.kwargs ?? {};
    const url = String(spec.url ?? "");
    if (url) {
      const id = String(spec.id ?? url);
      dock.openWebPage(id, String(spec.title ?? "Web"), url, pageSize(spec.size));
    }
  } else if (is(event, "logout")) {
    // Server-side @quit: raise the quit menu instead of silently reconnecting.
    const reason = Array.isArray(env.args) ? env.args[0] : env.args;
    loggedOut(String(reason ?? "quit"));
  } else if (is(event, "screenreader_mode")) {
    // The server's flag was set on (a saved @option restored at login, or
    // @option now). Follow it. Only "on" is followed: turning the client's
    // mode off stays the player's call in Settings, so a stale saved "off"
    // cannot undo a layout they chose.
    const on = !!(env.kwargs ?? {}).on;
    if (on && !settings.screenreader) {
      settings.screenreader = true;
      settings.channelEcho = true;
      settings.music = false;
      announcer.now("Screen reader mode on, from your saved game option. One view at a time.");
    }
  } else if (is(event, "help_view")) {
    // A typed `help`: show the page in the help panel, not the terminal.
    const page = env.kwargs && Object.keys(env.kwargs).length ? env.kwargs : Array.isArray(env.args) ? env.args[0] : env.args;
    if (page) {
      help.show(page);
      dock.openHelp();
    }
  } else if (is(event, "player_mention")) {
    chat.onMention(env.kwargs ?? {});
  } else if (is(event, "completion_lexicon")) {
    // Pushed from the game's azaban_hello: what verbs exist changes rarely, so
    // the command line completes from this instead of asking per keystroke.
    lexicon.setVerbs((env.kwargs ?? {}).verbs);
  } else if (is(event, "image") || is(event, "audio") || is(event, "video") || is(event, "youtube")) {
    const url = Array.isArray(env.args) ? env.args[0] : env.args;
    const kw = env.kwargs ?? {};
    if (!url) return;
    // Room BGM / @music use play_yt; skip youtube URL OOB for playback (avoids dual-OOB races).
    if (is(event, "youtube")) return;
    media.add(event, String(url), { loop: !!(kw.loop ?? kw.looping) });
  } else if (is(event, "play_yt")) {
    const args = Array.isArray(env.args) ? env.args : [];
    const rawId = args[0];
    oobTrace("play_yt", args);
    if (rawId != null) {
      media.playYoutube(String(rawId), parseFloat(String(args[1] ?? 0)), !!(args[2] === 1 || args[2] === true));
    }
  } else if (is(event, "stop_music")) {
    oobTrace("stop_music", env.kwargs ?? {});
    const kw = env.kwargs ?? {};
    const fadeMs = kw.fade_out != null ? Number(kw.fade_out) * 1000 : undefined;
    media.stop(fadeMs);
  } else if (is(event, "stop_music_now")) {
    oobTrace("stop_music_now");
    media.stopNow();
  } else if (is(event, "STOP_AUDIO")) {
    const kw = env.kwargs ?? {};
    const fadeMs = kw.fade_out != null ? Number(kw.fade_out) * 1000 : undefined;
    media.stop(fadeMs);
  } else if (is(event, "yt_set_loop")) {
    const args = Array.isArray(env.args) ? env.args : [];
    media.setYtLoop(!!(args[0] === 1 || args[0] === true));
  } else if (is(event, "play_music")) {
    const url = Array.isArray(env.args) ? env.args[0] : env.args;
    if (url) media.playMusic(String(url));
  } else if (is(event, "PLAY_AUDIO")) {
    const kw = env.kwargs ?? {};
    const url = kw.url ?? (Array.isArray(env.args) ? env.args[0] : env.args);
    if (url) {
      media.playAudio(String(url), {
        loop: !!kw.loop,
        volume: kw.volume != null ? Number(kw.volume) : undefined,
        fadeIn: kw.fade_in != null ? Number(kw.fade_in) : undefined,
      });
    }
  } else if (is(event, "SET_AUDIO_VOLUME")) {
    const kw = env.kwargs ?? {};
    if (kw.volume != null) {
      media.setAudioVolume(Number(kw.volume), kw.fade != null ? Number(kw.fade) : 1);
    }
  } else if (is(event, "editor_open") || is(event, "editor_close") || is(event, "editor_status")) {
    legacyEmitter.emit(event, env.args ?? [], env.kwargs ?? {});
  } else if (event.startsWith("community_")) {
    toasts.fromCommunity(event, env.kwargs ?? {});
  }
});

// The saved log is read first, so the connection can ask the Portal for the gap
// in it and nothing more. `boot` never rejects and never waits long, and the
// connection starts either way.
savedLog.init();
void savedLog.boot().finally(() => connection.init());

const target = document.getElementById("evennia-shell") ?? document.body;
mount(App, { target });
