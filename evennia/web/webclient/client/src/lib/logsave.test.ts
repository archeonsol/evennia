import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// buildTranscript walks the DOM, which this environment lacks; the file it makes is not the point here.
vi.mock("./transcript", () => ({
  buildTranscript: vi.fn(() => ({ body: "the log", mime: "text/plain", ext: "txt" })),
}));

import { QUIT_LOG_KEEP_MS, quitLog, saveTranscript } from "./logsave.svelte";
import type { LogLine } from "./session.svelte";
import { buildTranscript } from "./transcript";

function line(id: number, text: string): LogLine {
  return { id, html: text, text, type: "text", ts: 1 } as LogLine;
}

describe("the quit screen's copy of the log", () => {
  beforeEach(() => vi.useFakeTimers());

  afterEach(() => {
    quitLog.drop();
    vi.useRealTimers();
  });

  it("keeps a copy that later changes to the scrollback do not reach", () => {
    const archive = [line(1, "Mira tells you: meet me at the docks")];
    quitLog.keep(archive);
    archive.length = 0;
    expect(quitLog.lines.map((l) => l.text)).toEqual(["Mira tells you: meet me at the docks"]);
  });

  it("lets the copy go when the time to save it is up", () => {
    quitLog.keep([line(1, "a line")]);
    vi.advanceTimersByTime(QUIT_LOG_KEEP_MS - 1);
    expect(quitLog.lines).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(quitLog.lines).toEqual([]);
  });

  it("keeps nothing for an empty log, so the quit screen offers no Save", () => {
    quitLog.keep([]);
    expect(quitLog.lines).toEqual([]);
  });

  it("starts the time again for a second logout", () => {
    quitLog.keep([line(1, "first visit")]);
    vi.advanceTimersByTime(QUIT_LOG_KEEP_MS - 10);
    quitLog.keep([line(2, "second visit")]);
    vi.advanceTimersByTime(QUIT_LOG_KEEP_MS - 10);
    expect(quitLog.lines.map((l) => l.text)).toEqual(["second visit"]);
  });
});

describe("saving a transcript", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  it("downloads the lines in the format asked for", () => {
    const anchor = { href: "", download: "", click: vi.fn() };
    vi.stubGlobal("document", { createElement: vi.fn(() => anchor) });
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { createObjectURL: vi.fn(() => "blob:log"), revokeObjectURL });
    const lines = [line(1, "a line")];

    saveTranscript(lines, "txt", true);

    expect(buildTranscript).toHaveBeenCalledWith(lines, "txt", expect.objectContaining({ timestamps: true }));
    expect(anchor.href).toBe("blob:log");
    expect(anchor.download).toMatch(/^underspire-log-[\d-]+\.txt$/);
    expect(anchor.click).toHaveBeenCalledOnce();
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:log");
  });
});
