import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FightStore, LINGER_MS, tableOf, type FightLinks } from "./fight.svelte";

const YOU = { name: "You", you: true, hurt: ["hurt", ""], stance: ["jerboa", ""], wounds: "left leg bleeding" };
const BRICK = {
  name: "Brick",
  target: true,
  handle: "e1",
  hurt: ["badly hurt", ""],
  state: ["wide open", "good"],
  stance: ["pitviper", ""],
  match: ["loses to yours", "good"],
};
const MOTH = { name: "Moth", handle: "e2" };

function sent(extra: Record<string, unknown> = {}) {
  return {
    on: true,
    rows: [YOU, BRICK, MOTH],
    next: "jerboa stance, stomp",
    idle: "just fighting",
    undo: ["moves none", "stance none"],
    breath: { blocks: 8, left: 5, after: 3, say: "You still have some breath left." },
    gun: ["Gun", "empty", "bad"],
    ...extra,
  };
}

function store(answer: unknown = {}) {
  const links = {
    ask: vi.fn(async (_action: string, _data?: unknown) => answer),
    type: vi.fn(),
    say: vi.fn(),
  } satisfies FightLinks;
  return { fight: new FightStore(links), links };
}

describe("the table that the game sends", () => {
  it("is taken as it is", () => {
    const table = tableOf(sent({ more: "and 2 more", now: "feint" }))!;
    expect(table.rows.map((row) => row.name)).toEqual(["You", "Brick", "Moth"]);
    expect(table.rows[1]).toEqual({
      name: "Brick",
      you: false,
      target: true,
      handle: "e1",
      hurt: ["badly hurt", ""],
      state: ["wide open", "good"],
      stance: ["pitviper", ""],
      match: ["loses to yours", "good"],
      wounds: undefined,
    });
    expect(table).toMatchObject({
      more: "and 2 more",
      now: "feint",
      next: "jerboa stance, stomp",
      idle: "just fighting",
      undo: ["moves none", "stance none"],
      gun: ["Gun", "empty", "bad"],
    });
  });

  it("is none without a fight, or when it makes no sense", () => {
    for (const raw of [{ on: false }, {}, null, undefined, "x", { on: true }, { on: true, rows: [] }, { on: true, rows: [{}] }]) {
      expect(tableOf(raw)).toBeNull();
    }
  });

  it("leaves out a cell that it cannot read and a color it does not know", () => {
    const table = tableOf({ on: true, rows: [{ name: "Brick", hurt: "hurt", state: ["ducking", "purple"], match: ["", "bad"] }] })!;
    expect(table.rows[0]).toMatchObject({ hurt: undefined, state: ["ducking", ""], match: undefined });
    expect(table).toMatchObject({ next: "", idle: "", undo: [], breath: undefined, gun: undefined });
  });

  it("keeps the blocks of the bar within the bar", () => {
    const bar = (breath: unknown) => tableOf(sent({ breath }))!.breath;
    expect(bar({ blocks: 8, left: 5, after: 3 })).toMatchObject({ blocks: 8, left: 5, after: 3 });
    expect(bar({ blocks: 8, left: 12, after: 9 })).toMatchObject({ left: 8, after: 8 });
    expect(bar({ blocks: 8, left: 2, after: 5 })).toMatchObject({ left: 2, after: 2 });
    expect(bar({ blocks: 5000, left: -3 })).toMatchObject({ blocks: 20, left: 0, after: 0 });
    expect(bar({ blocks: 0 })).toBeUndefined();
    expect(bar(undefined)).toBeUndefined();
  });
});

describe("the combat prompt", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("shows the last table for a moment when the fight is over", () => {
    const { fight } = store();
    fight.show(sent());
    expect(fight.over).toBe(false);
    fight.show({ on: false });
    expect(fight.table?.rows.length).toBe(3);
    expect(fight.over).toBe(true);
    vi.advanceTimersByTime(LINGER_MS - 1);
    expect(fight.table).not.toBeNull();
    vi.advanceTimersByTime(1);
    expect(fight.table).toBeNull();
    expect(fight.over).toBe(false);
  });

  it("stays for a new fight that begins in that moment", () => {
    const { fight } = store();
    fight.show(sent());
    fight.show({ on: false });
    fight.show({ on: false });
    fight.show(sent({ next: "" }));
    vi.advanceTimersByTime(LINGER_MS * 2);
    expect(fight.table?.next).toBe("");
    expect(fight.over).toBe(false);
  });

  it("shows nothing when there was no fight", () => {
    const { fight } = store();
    fight.show({ on: false });
    expect(fight.over).toBe(false);
    expect(fight.table).toBeNull();
  });

  it("tells the game whether it is drawn, and goes at once when it is switched off", () => {
    const { fight, links } = store();
    fight.sendPreference(true);
    expect(links.ask).toHaveBeenLastCalledWith("fight_prompt", { on: true });
    fight.show(sent());
    fight.sendPreference(false);
    expect(links.ask).toHaveBeenLastCalledWith("fight_prompt", { on: false });
    expect(fight.table).toBeNull();
  });

  it("types the lines that cancel what is set", () => {
    const { fight, links } = store();
    fight.cancel();
    fight.show(sent());
    fight.cancel();
    expect(links.type.mock.calls).toEqual([["moves none"], ["stance none"]]);
  });
});

describe("a click on a name", () => {
  it("types what the game says", async () => {
    const { fight, links } = store({ line: "attack first guard" });
    fight.show(sent());
    await fight.attack(fight.table!.rows[2]);
    expect(links.ask).toHaveBeenCalledWith("fight_prompt_turn", { handle: "e2" });
    expect(links.type.mock.calls).toEqual([["attack first guard"]]);
  });

  it("types nothing for the one they fight already, for themself, or when no words will do", async () => {
    const { fight, links } = store({ line: "" });
    fight.show(sent());
    for (const row of fight.table!.rows) await fight.attack(row);
    expect(links.ask).toHaveBeenCalledTimes(1);
    expect(links.type).not.toHaveBeenCalled();
  });

  it("types nothing when the game does not answer", async () => {
    const { fight, links } = store();
    links.ask.mockRejectedValue(new Error("closed"));
    fight.show(sent());
    await fight.attack(fight.table!.rows[2]);
    fight.sendPreference(true);
    await fight.readOut();
    expect(links.type).not.toHaveBeenCalled();
    expect(links.say).not.toHaveBeenCalled();
  });
});

describe("reading it out", () => {
  it("says what the game writes", async () => {
    const { fight, links } = store({ text: "You are hurt. Brick is badly hurt." });
    await fight.readOut();
    expect(links.ask).toHaveBeenCalledWith("fight_prompt_say");
    expect(links.say.mock.calls).toEqual([["You are hurt. Brick is badly hurt."]]);
  });
});
