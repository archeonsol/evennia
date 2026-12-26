// The combat prompt: how the fight of this character stands, as the game last said.
//
// The game sends the whole table whenever something in it has changed, in its own words, to a
// client that has asked for it (`fight:fight_prompt`). The client works nothing out: it draws what
// it was sent. Whatever the player clicks is typed for them, so a click does what a command does
// and nothing more.

import { announcer } from "./announce.svelte";
import { commands } from "./commands.svelte";
import { connection } from "./evennia.svelte";

/** Good news for the player, bad news, nothing to look at, or none of these. It picks the color of a word. */
export type Tone = "good" | "bad" | "dim" | "";
export type Cell = [string, Tone];

export interface FightRow {
  name: string;
  you?: boolean;
  /** Whom the reader strikes at. */
  target?: boolean;
  /** Names an opponent to the game when their name is clicked. */
  handle?: string;
  hurt?: Cell;
  /** The state they are in for a moment: on the ground, wide open, half blind. */
  state?: Cell;
  stance?: Cell;
  match?: Cell;
  wounds?: string;
}

export interface FightBreath {
  blocks: number;
  left: number;
  /** The blocks that are left when the next move is made. */
  after: number;
  say?: string;
  word?: string;
}

export interface FightTable {
  rows: FightRow[];
  more?: string;
  now?: string;
  /** What comes with the next blows. Empty when nothing is set, and then `idle` stands there. */
  next: string;
  idle: string;
  /** The lines to type to cancel it. */
  undo: string[];
  breath?: FightBreath;
  gun?: [string, string, Tone];
}

/** How long the last table stays when the fight is over, in milliseconds. */
export const LINGER_MS = 3000;

const TONES = new Set<unknown>(["good", "bad", "dim", ""]);

function cell(raw: unknown): Cell | undefined {
  if (!Array.isArray(raw) || !raw[0]) return undefined;
  return [String(raw[0]), TONES.has(raw[1]) ? (raw[1] as Tone) : ""];
}

function rowOf(raw: any): FightRow | null {
  const name = String(raw?.name ?? "");
  if (!name) return null;
  return {
    name,
    you: raw.you === true,
    target: raw.target === true,
    handle: raw.handle ? String(raw.handle) : undefined,
    hurt: cell(raw.hurt),
    state: cell(raw.state),
    stance: cell(raw.stance),
    match: cell(raw.match),
    wounds: raw.wounds ? String(raw.wounds) : undefined,
  };
}

function breathOf(raw: any): FightBreath | undefined {
  const blocks = Math.min(20, Math.max(0, Math.floor(Number(raw?.blocks) || 0)));
  if (!blocks) return undefined;
  const count = (value: unknown) => Math.min(blocks, Math.max(0, Math.floor(Number(value) || 0)));
  const left = count(raw.left);
  return {
    blocks,
    left,
    after: Math.min(left, count(raw.after)),
    say: raw.say ? String(raw.say) : undefined,
    word: raw.word ? String(raw.word) : undefined,
  };
}

/** The table in a `fight_prompt` event, or null when it says that there is no fight. */
export function tableOf(raw: any): FightTable | null {
  if (raw?.on !== true || !Array.isArray(raw.rows)) return null;
  const rows = raw.rows.map(rowOf).filter((row: FightRow | null): row is FightRow => row !== null);
  if (!rows.length) return null;
  const gun = cell(raw.gun?.slice?.(1));
  return {
    rows,
    more: raw.more ? String(raw.more) : undefined,
    now: raw.now ? String(raw.now) : undefined,
    next: String(raw.next ?? ""),
    idle: String(raw.idle ?? ""),
    undo: Array.isArray(raw.undo) ? raw.undo.map(String) : [],
    breath: breathOf(raw.breath),
    gun: gun ? [String(raw.gun[0]), ...gun] : undefined,
  };
}

export interface FightLinks {
  /** A typed request to the game's `fight` namespace. */
  ask(action: string, data?: unknown): Promise<any>;
  /** Type a line for the player. */
  type(line: string): void;
  /** Say something to a screen reader. */
  say(text: string): void;
}

const LINKS: FightLinks = {
  ask: (action, data) => connection.request("fight", action, data),
  type: (line) => commands.run(line),
  say: (text) => announcer.now(text),
};

export class FightStore {
  /** The table on show, or null when there is none. */
  table = $state.raw<FightTable | null>(null);
  /** The fight is over and its last table is about to go. */
  over = $state(false);
  private readonly links: FightLinks;
  private timer: ReturnType<typeof setTimeout> | null = null;

  constructor(links: FightLinks = LINKS) {
    this.links = links;
  }

  /** Take what the game sent. */
  show(raw: unknown): void {
    const table = tableOf(raw);
    if (table) {
      this.stop();
      this.over = false;
      this.table = table;
    } else if (this.table && !this.over) {
      this.over = true;
      this.timer = setTimeout(() => this.clear(), LINGER_MS);
    }
  }

  /** Take the table away at once: it was switched off, or the player has left. */
  clear(): void {
    this.stop();
    this.over = false;
    this.table = null;
  }

  private stop(): void {
    if (this.timer !== null) clearTimeout(this.timer);
    this.timer = null;
  }

  /** Tell the game whether this client draws the table. It answers with the fight as it stands. */
  sendPreference(on: boolean): void {
    if (!on) this.clear();
    this.links.ask("fight_prompt", { on }).catch(() => {
      /* offline, or a game without the prompt: asked again on the next connect */
    });
  }

  /** Cancel what is set for the next blows. */
  cancel(): void {
    for (const line of this.table?.undo ?? []) this.links.type(line);
  }

  /** Attack the opponent whose name was clicked. The game says how to name them, and that is typed. */
  async attack(row: FightRow): Promise<void> {
    if (!row.handle || row.target || this.over) return;
    try {
      const line = String((await this.links.ask("fight_prompt_turn", { handle: row.handle }))?.line ?? "");
      if (line) this.links.type(line);
    } catch {
      /* the fight is over, or the link is down */
    }
  }

  /** Read the combat prompt out in whole sentences. */
  async readOut(): Promise<void> {
    try {
      const text = String((await this.links.ask("fight_prompt_say"))?.text ?? "");
      if (text) this.links.say(text);
    } catch {
      /* not in the game */
    }
  }
}

export const fight = new FightStore();
