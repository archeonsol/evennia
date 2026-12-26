// Reactive, persisted shell settings. The store writes every value onto <html>
// as data-* attributes and CSS vars; all styling and effects key off those, so a
// change is a single attribute/var flip. Grouped conceptually into Visual, CRT,
// Audio and Text (see SettingsPanel).

import type { RecallKeys } from "./history";
import type { TabAlertMode } from "./tabalert";

export type ThemeName = "haemal" | "amber" | "abyssal" | "sanctum" | "matrix" | "custom";
/** "panel" docks the page in the shell; "window" opens it in a browser window. */
export type WebPageMode = "panel" | "window";

export const THEMES: { id: ThemeName; label: string }[] = [
  { id: "haemal", label: "Haemal - Blood" },
  { id: "amber", label: "Amber - Phosphor" },
  { id: "abyssal", label: "Abyssal - Deep Blue" },
  { id: "sanctum", label: "Sanctum - Gold" },
  { id: "matrix", label: "Matrix - Green" },
  { id: "custom", label: "Custom - your colours" },
];

// CSS vars the custom-theme editor exposes. Keys map to --var names.
export const CUSTOM_VARS: { key: string; var: string; label: string }[] = [
  { key: "bg", var: "--bg", label: "Background" },
  { key: "bgElev", var: "--bg-elev", label: "Panel" },
  { key: "fg", var: "--fg", label: "Text" },
  { key: "accent", var: "--accent", label: "Accent" },
  { key: "accentBright", var: "--accent-bright", label: "Accent bright" },
  { key: "gold", var: "--gold", label: "Gold" },
  { key: "alert", var: "--alert", label: "Alert" },
];

const CUSTOM_DEFAULTS: Record<string, string> = {
  bg: "#0d0b0f",
  bgElev: "#15121a",
  fg: "#d6cbb8",
  accent: "#7a2233",
  accentBright: "#c8324a",
  gold: "#c9a44c",
  alert: "#e5484d",
};

// Every stack names its width-matched "Shell Glyphs" face straight after its
// primary. The primary covers Latin; the fallback covers the box-drawing, block
// and arrow ranges the primary's webfont subset drops, at that primary's exact
// advance. Drop the fallback and the game's tables tear - see
// styles/glyph-fallback.css, which also carries the size-adjust maths. A new
// entry here needs a face for its advance/em, not whichever one looks closest.
export const FONTS: { id: string; label: string; stack: string }[] = [
  { id: "plex", label: "IBM Plex Mono", stack: '"IBM Plex Mono", "Shell Glyphs 600", ui-monospace, monospace' },
  { id: "jetbrains", label: "JetBrains Mono", stack: '"JetBrains Mono", "Shell Glyphs 600", ui-monospace, monospace' },
  { id: "fira", label: "Fira Code", stack: '"Fira Code", "Shell Glyphs 600", ui-monospace, monospace' },
  { id: "space", label: "Space Mono", stack: '"Space Mono", "Shell Glyphs 612", ui-monospace, monospace' },
  { id: "sharetech", label: "Share Tech Mono", stack: '"Share Tech Mono", "Shell Glyphs 540", ui-monospace, monospace' },
  { id: "vt323", label: "VT323 - Retro", stack: '"VT323", "Shell Glyphs 400", ui-monospace, monospace' },
  { id: "system", label: "System Mono", stack: 'ui-monospace, "Cascadia Mono", Menlo, Consolas, "Shell Glyphs", monospace' },
];

export const EMBER_THEMES: { id: string; label: string; colors: string[] }[] = [
  { id: "ash", label: "Ash & Ember", colors: ["#e0602a", "#c9a44c", "#8a3a1a"] },
  { id: "plasma", label: "Plasma Storm - Cyan/Purple", colors: ["#39d0ff", "#9b6bff", "#6fe0ff"] },
  { id: "warp", label: "Warp - Green", colors: ["#39ff88", "#8affb0", "#2f9a5a"] },
  { id: "sanguine", label: "Sanguine - Blood", colors: ["#e0362b", "#b21f1a", "#ff6a5a"] },
  { id: "reliquary", label: "Reliquary - Gold", colors: ["#ecc972", "#c9a44c", "#fff0b8"] },
];

const KEY = "underspire.settings.v2";

interface Persisted {
  theme: ThemeName;
  font: string;
  fontSize: number;
  lineHeight: number;
  scanlines: boolean;
  scanlineOpacity: number; // 0..30 (%)
  flicker: boolean;
  vignette: boolean;
  vignetteIntensity: number; // 0..100 (%)
  glow: boolean;
  embers: boolean;
  emberTheme: string;
  emberIntensity: number; // 0..100
  keyboardSfx: boolean;
  keyboardVolume: number; // 0..100 (%) of the click's reference level
  music: boolean;
  typewriterMs: number; // per-line reveal duration; 0 = off
  sceneStrip: boolean;
  /** In a fight, show how the character and the others are doing, above the command line. */
  combatPrompt: boolean;
  notifyDesktop: boolean;
  notifySound: boolean;
  /** What flashes the browser tab while the player is away from it. */
  tabAlert: TabAlertMode;
  screenreader: boolean;
  reduceMotion: boolean;
  hidePrompt: boolean;
  /** Speak each new line of game output through the announcer. */
  speakOutput: boolean;
  /** Copy channel messages into the terminal, as telnet shows them. */
  channelEcho: boolean;
  /** Where a server-opened web page (the grid, notes, editors) goes. */
  webPages: WebPageMode;
  /** Show each command you send in the terminal, as a MUD client's local echo does. */
  echoCommands: boolean;
  /** Leave the sent command in the command line, selected, instead of clearing it. */
  keepCommand: boolean;
  /** When Up and Down walk from typed text into the history (lib/history.ts). */
  historyKeys: RecallKeys;
  /** Leave the compose pad open after sending from it, for the next pose. */
  composeStaysOpen: boolean;
  /** Let the browser underline misspellings in the command line and compose pad. */
  spellcheck: boolean;
  /** Show help in its own panel instead of printing it into the terminal. */
  helpPanel: boolean;
  /** Underline the game's lore words in the log, and show a note on a hover or a tap. */
  loreTips: boolean;
  /** Keep the log on this device, so a reload or a restart does not take it (lib/savedlog.svelte.ts). */
  rememberLog: boolean;
  customColors: Record<string, string>;
}

const DEFAULTS: Persisted = {
  theme: "haemal",
  font: "plex",
  fontSize: 15,
  lineHeight: 1.5,
  scanlines: true,
  scanlineOpacity: 14,
  flicker: true,
  vignette: true,
  vignetteIntensity: 70,
  glow: true,
  embers: false,
  emberTheme: "ash",
  emberIntensity: 45,
  keyboardSfx: false,
  keyboardVolume: 50,
  music: true,
  typewriterMs: 275,
  sceneStrip: true,
  combatPrompt: true,
  notifyDesktop: false,
  notifySound: true,
  tabAlert: "any",
  screenreader: false,
  reduceMotion:
    typeof matchMedia === "function" &&
    matchMedia("(prefers-reduced-motion: reduce)").matches,
  hidePrompt: false,
  speakOutput: true,
  channelEcho: false,
  webPages: "panel",
  echoCommands: false,
  keepCommand: false,
  historyKeys: "edge",
  composeStaysOpen: false,
  spellcheck: true,
  helpPanel: true,
  loreTips: true,
  rememberLog: true,
  customColors: { ...CUSTOM_DEFAULTS },
};

const RANGES = {
  fontSize: [12, 22],
  lineHeight: [1.2, 1.9],
  scanlineOpacity: [0, 30],
  vignetteIntensity: [0, 100],
  emberIntensity: [0, 100],
  typewriterMs: [0, 1500],
  keyboardVolume: [0, 100],
} as const;

function load(): Persisted {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) return { ...DEFAULTS, ...JSON.parse(raw) };
  } catch {
    /* ignore */
  }
  return { ...DEFAULTS };
}

function fontStack(id: string): string {
  return (FONTS.find((f) => f.id === id) ?? FONTS[0]).stack;
}

class Settings {
  theme = $state<ThemeName>(DEFAULTS.theme);
  font = $state(DEFAULTS.font);
  fontSize = $state(DEFAULTS.fontSize);
  lineHeight = $state(DEFAULTS.lineHeight);
  scanlines = $state(DEFAULTS.scanlines);
  scanlineOpacity = $state(DEFAULTS.scanlineOpacity);
  flicker = $state(DEFAULTS.flicker);
  vignette = $state(DEFAULTS.vignette);
  vignetteIntensity = $state(DEFAULTS.vignetteIntensity);
  glow = $state(DEFAULTS.glow);
  embers = $state(DEFAULTS.embers);
  emberTheme = $state(DEFAULTS.emberTheme);
  emberIntensity = $state(DEFAULTS.emberIntensity);
  keyboardSfx = $state(DEFAULTS.keyboardSfx);
  keyboardVolume = $state(DEFAULTS.keyboardVolume);
  music = $state(DEFAULTS.music);
  typewriterMs = $state(DEFAULTS.typewriterMs);
  sceneStrip = $state(DEFAULTS.sceneStrip);
  combatPrompt = $state(DEFAULTS.combatPrompt);
  notifyDesktop = $state(DEFAULTS.notifyDesktop);
  notifySound = $state(DEFAULTS.notifySound);
  tabAlert = $state<TabAlertMode>(DEFAULTS.tabAlert);
  screenreader = $state(DEFAULTS.screenreader);
  reduceMotion = $state(DEFAULTS.reduceMotion);
  hidePrompt = $state(DEFAULTS.hidePrompt);
  speakOutput = $state(DEFAULTS.speakOutput);
  channelEcho = $state(DEFAULTS.channelEcho);
  webPages = $state<WebPageMode>(DEFAULTS.webPages);
  echoCommands = $state(DEFAULTS.echoCommands);
  keepCommand = $state(DEFAULTS.keepCommand);
  historyKeys = $state<RecallKeys>(DEFAULTS.historyKeys);
  composeStaysOpen = $state(DEFAULTS.composeStaysOpen);
  spellcheck = $state(DEFAULTS.spellcheck);
  helpPanel = $state(DEFAULTS.helpPanel);
  loreTips = $state(DEFAULTS.loreTips);
  rememberLog = $state(DEFAULTS.rememberLog);
  customColors = $state<Record<string, string>>({ ...CUSTOM_DEFAULTS });
  private _lastSR: boolean | null = null;
  private _lastHelp: boolean | null = null;
  private _lastFight: boolean | null = null;

  /** Help goes to the panel unless the player chose the log, or reads by screen reader. */
  get helpInPanel(): boolean {
    return this.helpPanel && !this.screenreader;
  }

  init(): void {
    const p = load();
    for (const k of Object.keys(DEFAULTS) as (keyof Persisted)[]) {
      (this as any)[k] = p[k];
    }
    $effect.root(() => {
      $effect(() => this.apply());
    });
  }

  private apply(): void {
    const root = document.documentElement;
    // Reduced motion / screenreader force the heavy visual effects off.
    const calm = this.reduceMotion || this.screenreader;
    root.setAttribute("data-theme", this.theme);
    // Custom theme: paint the picked colours as inline CSS vars (else clear them).
    for (const cv of CUSTOM_VARS) {
      if (this.theme === "custom") {
        root.style.setProperty(cv.var, this.customColors[cv.key] ?? CUSTOM_DEFAULTS[cv.key]);
      } else {
        root.style.removeProperty(cv.var);
      }
    }
    root.style.setProperty("--font-mono", fontStack(this.font));
    root.style.setProperty("--shell-font-size", `${this.fontSize}px`);
    root.style.setProperty("--shell-line-height", String(this.lineHeight));
    root.style.setProperty("--scanline-opacity", String(this.scanlineOpacity / 100));
    root.style.setProperty("--vignette-intensity", String(this.vignetteIntensity / 100));
    // Shared hook so CSS-only effects (e.g. ANSI blink) can suppress motion.
    root.toggleAttribute("data-calm", calm);
    root.toggleAttribute("data-scanlines", this.scanlines && !calm);
    root.toggleAttribute("data-flicker", this.flicker && !calm);
    root.toggleAttribute("data-vignette", this.vignette && !calm);
    root.toggleAttribute("data-glow", this.glow && !calm);
    root.toggleAttribute("data-embers", this.embers && !calm);
    root.toggleAttribute("data-scene-strip", this.sceneStrip);
    root.toggleAttribute("data-kbd-sfx", this.keyboardSfx);
    root.toggleAttribute("data-screenreader", this.screenreader);
    // A screen reader reads the words themselves, and a note that only a pointer can
    // open would be a dead underline: lore words are not marked there at all.
    root.toggleAttribute("data-lore-tips", this.loreTips && !this.screenreader);
    // Mirror screenreader to the server so its rendering matches (telnet parity).
    if (this._lastSR !== this.screenreader) {
      this._lastSR = this.screenreader;
      import("./evennia.svelte").then(({ connection }) => {
        connection.sendOobRaw("webclient_options", [], { SCREENREADER: this.screenreader });
      });
    }
    // Tell the game where help goes. Sent again on every connect (main.ts),
    // since a send before the socket opens is dropped.
    if (this._lastHelp !== this.helpInPanel) {
      this._lastHelp = this.helpInPanel;
      const panel = this.helpInPanel;
      import("./help.svelte").then(({ help }) => help.sendPreference(panel));
    }
    // The same for the combat prompt: the game does no work for a client that does not draw it.
    if (this._lastFight !== this.combatPrompt) {
      this._lastFight = this.combatPrompt;
      const on = this.combatPrompt;
      import("./fight.svelte").then(({ fight }) => fight.sendPreference(on));
    }
    this.save();
  }

  private save(): void {
    try {
      const out: any = {};
      for (const k of Object.keys(DEFAULTS)) out[k] = (this as any)[k];
      localStorage.setItem(KEY, JSON.stringify(out));
    } catch {
      /* ignore */
    }
  }
}

export const settings = new Settings();
export { RANGES };
