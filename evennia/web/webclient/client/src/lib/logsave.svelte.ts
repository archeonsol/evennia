// Saving the scrollback as a file: from the log's Save menu, and from the quit screen.
//
// A quit empties the scrollback before the quit screen shows (`forget` in
// accountSession.ts), because the next person at a shared browser must find
// nothing of the last account. A player who quits and only then remembers the
// log gets one more chance: `loggedOut` hands the lines to `quitLog`, and the
// quit screen saves from that copy. The copy lives in this page's memory alone,
// and only for QUIT_LOG_KEEP_MS. Reconnect reloads the page and Leave navigates
// away, so either one ends it, and a quit screen left open on a shared machine
// loses it when the time is up.

import type { LogLine } from "./session.svelte";
import { buildTranscript, type TranscriptFormat } from "./transcript";

export interface SaveFormat {
  id: TranscriptFormat;
  label: string;
  hint: string;
}

//: What each download format is for, in the order the menus offer them.
//: HTML leads because it is the only one that keeps the colours *and* opens
//: anywhere; .txt is last because it is the one that throws them away.
export const SAVE_FORMATS: readonly SaveFormat[] = [
  { id: "html", label: "HTML", hint: "colours, opens in a browser" },
  { id: "ansi", label: "ANSI", hint: "colour codes, for a terminal or MUD client" },
  { id: "txt", label: "Text", hint: "plain, no colour" },
];

/** How long the quit screen can still save the log after a logout: ten minutes. */
export const QUIT_LOG_KEEP_MS = 10 * 60 * 1000;

/** Download `lines` as a transcript in `format`, named for the moment it was saved. */
export function saveTranscript(lines: LogLine[], format: TranscriptFormat, timestamps: boolean): void {
  const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
  const file = buildTranscript(lines, format, { timestamps, title: `Underspire log ${stamp}` });
  const url = URL.createObjectURL(new Blob([file.body], { type: file.mime }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `underspire-log-${stamp}.${file.ext}`;
  a.click();
  URL.revokeObjectURL(url);
}

/** The scrollback as it stood at the last logout, for the quit screen's Save. */
class QuitLog {
  /** Empty when there is nothing to save, or once the time to save it is up. */
  lines = $state.raw<LogLine[]>([]);
  #timer: ReturnType<typeof setTimeout> | null = null;

  /** Keep a copy of `lines` for QUIT_LOG_KEEP_MS. Later changes to the scrollback do not reach it. */
  keep(lines: readonly LogLine[]): void {
    this.drop();
    if (!lines.length) return;
    this.lines = lines.slice();
    this.#timer = setTimeout(() => this.drop(), QUIT_LOG_KEEP_MS);
  }

  /** Let the copy go now: the time is up, or another account signed in. */
  drop(): void {
    if (this.#timer !== null) clearTimeout(this.#timer);
    this.#timer = null;
    this.lines = [];
  }
}

export const quitLog = new QuitLog();
