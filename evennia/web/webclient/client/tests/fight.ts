// Browser checks for the combat prompt. Run with `npm run test:browser -- fight`.
//
// The real component and store run against a stubbed connection. The page plays the game: it sends the
// tables that docs/combat_prompt.md shows and answers the click on a name. `window.__fightShow` draws one
// of them by name, so the runner and a person can look at each.

import { mount, tick } from "svelte";

import "../src/styles/themes.css";
import "../src/styles/shell.css";
import FightPrompt from "../src/components/FightPrompt.svelte";
import { connection } from "../src/lib/evennia.svelte";
import { fight } from "../src/lib/fight.svelte";

declare global {
  interface Window {
    __fightTest?: { done: boolean; failures: number; results: string[] };
    __fightShow?: (name: string, width?: number, theme?: string) => Promise<void>;
  }
}

const results: string[] = [];
let failures = 0;
const pageErrors: string[] = [];
function check(name: string, cond: boolean, detail = ""): void {
  if (cond) results.push(`PASS ${name}`);
  else {
    failures++;
    results.push(`FAIL ${name}${detail ? `: ${detail}` : ""}`);
  }
}
window.addEventListener("error", (e) => pageErrors.push(String(e.message)));
window.addEventListener("unhandledrejection", (e) => pageErrors.push(String(e.reason)));

async function settle(frames = 3): Promise<void> {
  for (let i = 0; i < frames; i++) {
    await tick();
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
  }
}

const typed: string[] = [];
const asked: { action: string; data: any }[] = [];
(connection as any).state = "open";
(connection as any).request = async (_ns: string, action: string, data: any) => {
  asked.push({ action, data });
  if (action === "fight_prompt_turn") return { line: "attack Moth" };
  return {};
};
connection.sendCommand = (line: string) => {
  typed.push(line);
};

const bar = (left: number, after = left, word?: string) => ({
  blocks: 8,
  left,
  after,
  say: "You still have some breath left.",
  ...(word ? { word } : {}),
});
const YOU = { name: "You", you: true, hurt: ["hurt", ""], stance: ["jerboa", ""], wounds: "left leg bleeding" };
const TABLES: Record<string, any> = {
  one: {
    rows: [
      YOU,
      { name: "Brick", target: true, handle: "e1", hurt: ["hurt", ""], state: ["on the ground", "good"], stance: ["no stance", "dim"], wounds: "right leg bleeding" },
    ],
    next: "stomp",
    undo: ["moves none"],
    breath: bar(6, 5),
  },
  three: {
    rows: [
      { name: "You", you: true, hurt: ["hurt", ""], stance: ["ironhorn", ""], wounds: "right arm bleeding, breathing hard" },
      { name: "Brick", target: true, handle: "e1", hurt: ["badly hurt", ""], state: ["half blind", "good"], stance: ["pitviper", ""], match: ["loses to yours", "good"], wounds: "left leg bleeding" },
      { name: "Moth", handle: "e2", hurt: ["unhurt", "dim"], stance: ["scorpion", ""], match: ["beats yours", "bad"] },
      { name: "a bald, heavily built man in a long grey coat", handle: "e3", hurt: ["hurt", ""], state: ["winding up", "bad"], stance: ["sootbear", ""], wounds: "bone sticking out of the right arm" },
    ],
    more: "and 2 more",
    now: "feint",
    next: "",
    breath: bar(5, 4),
  },
  gun: {
    rows: [
      { name: "You", you: true, hurt: ["hurt", ""], stance: ["pitviper", ""], wounds: "left arm bleeding" },
      { name: "Brick", target: true, handle: "e1", hurt: ["hurt", ""], state: ["ducking", "good"], stance: ["ashstag", ""], match: ["loses to yours", "good"], wounds: "right leg bleeding" },
    ],
    next: "headshot",
    undo: ["moves none"],
    breath: bar(7, 6),
    gun: ["Gun", "empty", "bad"],
  },
  smartgun: {
    rows: [YOU, { name: "Brick", target: true, handle: "e1", hurt: ["hurt", ""], stance: ["no stance", "dim"] }],
    next: "jerboa stance, headshot",
    undo: ["moves none", "stance none"],
    breath: bar(7, 6),
    gun: ["Smartgun", "5 left", ""],
  },
  hurt: {
    rows: [
      { name: "You", you: true, hurt: ["badly hurt", "bad"], state: ["off balance", "bad"], stance: ["no stance", "dim"], wounds: "left leg bleeding heavily, close to collapse" },
      { name: "Brick", target: true, handle: "e1", hurt: ["hurt", ""], stance: ["sootbear", ""] },
    ],
    next: "",
    breath: bar(1, 1, "winded"),
  },
  beast: {
    rows: [
      { name: "You", you: true, hurt: ["unhurt", "dim"], stance: ["ashstag", ""] },
      { name: "the jackal", target: true, handle: "e1", hurt: ["hurt", ""], match: ["beats your stance", "bad"] },
      { name: "someone", handle: "e4" },
    ],
    next: "",
    breath: bar(8),
  },
};
const send = (name: string, extra: any = {}) => fight.show({ on: true, idle: "just fighting", ...TABLES[name], ...extra });

const frame = document.getElementById("frame")!;
const line = document.getElementById("line") as HTMLInputElement;
mount(FightPrompt, { target: document.getElementById("prompt")! });
const $ = <T extends Element = HTMLElement>(sel: string) => frame.querySelector<T>(sel);
const $$ = (sel: string) => Array.from(frame.querySelectorAll<HTMLElement>(sel));
const text = (el: Element | null | undefined) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
const box = (el: Element) => el.getBoundingClientRect();
const shown = (el: Element) => box(el).width > 0 && box(el).height > 0;
const fits = (el: Element) => el.scrollWidth <= Math.ceil(box(el).width);

window.__fightShow = async (name, width = 1200, theme = "haemal") => {
  document.documentElement.dataset.theme = theme;
  frame.style.width = `${width}px`;
  fight.clear();
  send(name);
  await settle();
};

/** The contrast of a piece of text against the ground of the prompt. */
function contrast(el: Element, ground: string): number {
  const canvas = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
  const light = (color: string) => {
    canvas.fillStyle = color;
    canvas.fillRect(0, 0, 1, 1);
    const [r, g, b] = Array.from(canvas.getImageData(0, 0, 1, 1).data).map((v) => {
      const c = v / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const [a, b] = [light(getComputedStyle(el).color), light(ground)].sort((x, y) => y - x);
  return (a + 0.05) / (b + 0.05);
}

async function run(): Promise<void> {
  // ── Without a fight ──
  await settle();
  check("without a fight it takes no room", box($(".box")!).height === 0);

  // ── The columns ──
  await window.__fightShow!("three");
  const rows = $$(".row");
  check("each fighter has a row", rows.length === 4, String(rows.length));
  const lefts = rows.map((row) => Array.from(row.children).map((cell) => Math.round(box(cell).left)));
  check("the columns stand under each other", lefts.every((cells) => cells.join() === lefts[0].join()), JSON.stringify(lefts));
  check("every row has the same height", new Set(rows.map((row) => Math.round(box(row).height))).size === 1);
  check("the one they strike at has the mark, and nobody else", $$(".mark").map(text).join("|") === "|▸||", $$(".mark").map(text).join("|"));
  check("a long name is cut and does not push the rest", box(rows[3].children[0]).right <= box(rows[3].children[1]).left + 1);
  check("those without a row are counted", text($(".more")) === "and 2 more", text($(".more")));
  check("the move that is under way is named", text($(".now")) === "Now feint", text($(".now")));
  check("with nothing set there is no button", text($(".next")) === "just fighting" && !$(".foot .sh-cmd"), text($(".next")));
  const whole = text($(".fight"));
  check("no word of it says what the owner did not want", !/quiet|blows|round/i.test(whole), whole);

  // ── What stays in its place ──
  const before = { top: rows.map((row) => box(row).top), foot: box($(".foot")!).top, height: box($(".fight")!).height };
  send("three", { now: undefined, next: "jerboa stance, stomp", undo: ["moves none", "stance none"], breath: bar(2, 1) });
  await settle();
  const after = { top: $$(".row").map((row) => box(row).top), foot: box($(".foot")!).top, height: box($(".fight")!).height };
  check("what is set can be read to its end", fits($(".next > span")!), text($(".next")));
  check("nothing moves when a move is set", JSON.stringify(before) === JSON.stringify(after), `${JSON.stringify(before)} ${JSON.stringify(after)}`);
  const moving = $$(".fight, .fight *").filter((el) => {
    const style = getComputedStyle(el);
    return style.animationName !== "none";
  });
  check("nothing in it blinks or moves", moving.length === 0, moving.map((el) => el.className).join());

  // ── Breath ──
  const blocks = () => $$(".blocks i").map((el) => el.className.split(" ")[0]).join(" ");
  check("the bar shows what the next move takes", blocks() === "left cost spent spent spent spent spent spent", blocks());
  check("a screen reader has a sentence for the bar", $(".blocks")!.getAttribute("aria-label") === "You still have some breath left.");
  await window.__fightShow!("hurt");
  check("being winded is a word and another color", text($(".breath")) === "Breath winded" && $(".blocks")!.classList.contains("low"), text($(".breath")));

  // ── Clicks ──
  await window.__fightShow!("three");
  const names = $$("button.nm");
  check("only the others can be clicked", names.map(text).join("|") === "Moth|a bald, heavily built man in a long grey coat", names.map(text).join("|"));
  names[0].focus();
  names[0].click();
  await settle();
  check("a click on a name types what the game says", typed.join("|") === "attack Moth" && asked.at(-1)?.data?.handle === "e2", typed.join("|"));
  check("the keyboard is back on the command line", document.activeElement === line);
  await window.__fightShow!("smartgun");
  typed.length = 0;
  const cancel = $(".foot .sh-cmd")!;
  check("a stance and a move can both be read to their end", fits($(".next > span")!), text($(".next")));
  check("what is set can be canceled", text(cancel) === "Cancel" && text($(".next")).startsWith("jerboa stance, headshot"), text($(".next")));
  cancel.focus();
  cancel.click();
  await settle();
  check("and that types the lines for it", typed.join("|") === "moves none|stance none", typed.join("|"));
  check("the keyboard is back on the command line after that too", document.activeElement === line);

  // ── The end ──
  fight.show({ on: false });
  await settle();
  check("when the fight is over the last table stays for a moment, with nothing to click", $$(".row").length === 2 && !$(".fight button"));

  // ── A phone ──
  for (const name of Object.keys(TABLES)) {
    for (const width of [1200, 900, 700, 393, 320]) {
      await window.__fightShow!(name, width);
      const own = $(".fight")!;
      check(`${name} fits in ${width} px`, own.scrollWidth <= Math.ceil(box(own).width) && box(own).right <= box(frame).right + 0.5, `${own.scrollWidth} in ${box(own).width}`);
      const over = $$(".foot > *, .row > *").filter((el) => shown(el) && box(el).right > box(own).right + 0.5);
      check(`nothing of ${name} hangs over the edge at ${width} px`, over.length === 0, over.map((el) => el.className).join());
    }
  }
  await window.__fightShow!("three", 393);
  const phone = $$(".row");
  check("on a phone the stance of the one they strike at is there", shown(phone[1].querySelector(".stance")!));
  check("and that of the others is not", !shown(phone[2].querySelector(".stance")!) && !shown(phone[0].querySelector(".stance")!));
  check("their own wounds are there, on a line of their own", box(phone[0].querySelector(".wounds")!).top > box(phone[0].children[0]).top + 5);
  check("and those of the others are not", !shown(phone[1].querySelector(".wounds")!));
  check("it takes less than a third of a phone's screen", box($(".fight")!).height < 852 / 3, String(box($(".fight")!).height));

  // ── To be read ──
  for (const theme of ["haemal", "amber", "abyssal", "sanctum", "matrix"]) {
    let worst = { ratio: 99, what: "" };
    for (const name of Object.keys(TABLES)) {
      await window.__fightShow!(name, 1200, theme);
      const ground = getComputedStyle($(".fight")!).backgroundColor;
      for (const el of $$(".fight span, .fight button, .fight div")) {
        const own = Array.from(el.childNodes).some((node) => node.nodeType === Node.TEXT_NODE && node.textContent!.trim());
        if (!own || el.classList.contains("mark")) continue;
        const ratio = contrast(el, ground);
        if (ratio < worst.ratio) worst = { ratio, what: `${el.className} "${text(el)}"` };
      }
    }
    check(`every word can be read in the ${theme} theme`, worst.ratio >= 4.5, `${worst.ratio.toFixed(2)} ${worst.what}`);
  }
  await window.__fightShow!("three");
  check("it is a region with a name, and nothing in it speaks up by itself", $("section.fight")!.getAttribute("aria-label") === "Combat prompt" && !$(".fight [aria-live], .fight [role=status], .fight [role=alert]"));
  check("the page had no errors", pageErrors.length === 0, pageErrors.join(" | "));
}

run()
  .catch((e) => check("the page ran to the end", false, String(e?.stack ?? e)))
  .finally(() => {
    document.getElementById("results")!.textContent = results.join("\n");
    window.__fightTest = { done: true, failures, results };
  });
