// Rebindable global shortcuts. Core actions (palette, search, settings, clear)
// read their combo from here so users can remap them. Macro keys stay in the
// macros store; these are the shell's built-in actions.

const KEY = "underspire.keybinds.v1";

export interface Binding {
  id: string;
  label: string;
  combo: string;
}

const DEFAULTS: Binding[] = [
  { id: "palette", label: "Command palette", combo: "Ctrl+K" },
  { id: "search", label: "Search log", combo: "Ctrl+F" },
  { id: "settings", label: "Open settings", combo: "Ctrl+," },
  { id: "clear", label: "Clear buffer", combo: "Ctrl+L" },
  { id: "help", label: "Open help", combo: "F1" },
  // Focus jumps. A screen reader user otherwise tabs or arrows through every
  // panel to get from the command line to what the game just said.
  { id: "focusInput", label: "Go to command line", combo: "Alt+I" },
  { id: "focusOutput", label: "Go to game output", combo: "Alt+O" },
  { id: "focusChannels", label: "Go to channels", combo: "Alt+C" },
  { id: "focusScene", label: "Go to scene", combo: "Alt+R" },
  // The review cursor (lib/review.ts): read the scrollback a line at a time
  // without leaving the command line.
  { id: "reviewOlder", label: "Read the line before", combo: "Alt+ArrowUp" },
  { id: "reviewNewer", label: "Read the line after", combo: "Alt+ArrowDown" },
  { id: "reviewOldest", label: "Read the oldest line", combo: "Alt+Shift+ArrowUp" },
  { id: "reviewNewest", label: "Read the newest line", combo: "Alt+Shift+ArrowDown" },
  { id: "readFight", label: "Read the combat prompt", combo: "Alt+P" },
];

/** A combo as a player reads it: "Alt+ArrowUp" is shown as "Alt+Up". */
export function displayCombo(combo: string): string {
  return combo.replace(/Arrow(Up|Down|Left|Right)/g, "$1");
}

/**
 * The key a combo names. With Alt held, macOS Option turns a letter into a
 * symbol (Option+I is a dead key, Option+O is "ø"), so an Alt combo reads the
 * physical key instead, and "Alt+O" means the same key on every platform.
 */
function keyName(e: KeyboardEvent): string {
  if (e.altKey) {
    const m = /^(?:Key([A-Z])|Digit(\d))$/.exec(e.code ?? "");
    if (m) return m[1] ?? m[2];
  }
  return e.key.length === 1 ? e.key.toUpperCase() : e.key;
}

// Keys that only modify another key. Pressing Ctrl on its way to Ctrl+K
// fires a keydown whose key is "Control"; capturing that saved the combo
// "Ctrl+Control", which then matched every Ctrl press and ran the macro
// over and over.
const MODIFIER_KEYS = new Set(["Control", "Shift", "Alt", "Meta", "AltGraph", "CapsLock", "OS", "Hyper", "Super", "Fn"]);

/** True for a combo that names no real key, like "Ctrl+Control". */
export function isModifierOnly(combo: string | undefined | null): boolean {
  if (!combo) return false;
  return MODIFIER_KEYS.has(combo.split("+").pop() ?? "");
}

/** Build a combo string from an event, or null for plain typing and bare modifiers. */
export function comboFromEvent(e: KeyboardEvent): string | null {
  if (MODIFIER_KEYS.has(e.key)) return null;
  const isFn = /^F\d{1,2}$/.test(e.key);
  const mod = e.ctrlKey || e.metaKey || e.altKey;
  if (!isFn && !mod) return null;
  let s = "";
  if (e.ctrlKey || e.metaKey) s += "Ctrl+";
  if (e.altKey) s += "Alt+";
  if (e.shiftKey && !isFn) s += "Shift+";
  s += isFn ? e.key : keyName(e);
  return s;
}

/**
 * Alt+1 to Alt+9: which recent line to read back (1 is the newest), or null.
 * Fixed rather than rebindable: it is nine keys, and the digit is the argument.
 */
export function reviewIndex(e: KeyboardEvent): number | null {
  if (!e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return null;
  const m = /^Digit([1-9])$/.exec(e.code ?? "");
  return m ? Number(m[1]) : null;
}

class Keybinds {
  list = $state<Binding[]>([]);

  init(): void {
    try {
      const raw = localStorage.getItem(KEY);
      const saved: Binding[] = raw ? JSON.parse(raw) : [];
      // Merge defaults with saved (saved combos win; new defaults appear). A
      // saved bare-modifier combo is the old capture bug; fall back to default.
      this.list = DEFAULTS.map((d) => {
        const mine = saved.find((s) => s.id === d.id)?.combo;
        return { ...d, combo: mine && !isModifierOnly(mine) ? mine : d.combo };
      });
    } catch {
      this.list = structuredClone(DEFAULTS);
    }
  }

  combo(id: string): string {
    return this.list.find((b) => b.id === id)?.combo ?? "";
  }

  match(e: KeyboardEvent, id: string): boolean {
    const c = comboFromEvent(e);
    return !!c && c === this.combo(id);
  }

  set(id: string, combo: string): void {
    this.list = this.list.map((b) => (b.id === id ? { ...b, combo } : b));
    this.save();
  }

  private save(): void {
    try {
      localStorage.setItem(KEY, JSON.stringify(this.list));
    } catch {
      /* ignore */
    }
  }
}

export const keybinds = new Keybinds();
