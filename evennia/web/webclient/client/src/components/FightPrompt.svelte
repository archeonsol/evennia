<script lang="ts">
  // The combat prompt: one row for each fighter, in columns that stay where they are, and under them
  // what comes next. It is there only while the character fights. It never blinks, moves or counts,
  // and no live region reads it: a screen reader's user asks for it with a key (lib/fight.svelte.ts).
  import { fight, type Cell, type FightRow } from "../lib/fight.svelte";
  import { commandInput } from "../lib/focus";

  const table = $derived(fight.table);

  // A click types a command, so the keyboard goes back to the command line. The button that was
  // clicked is often gone a moment later.
  function act(run: () => unknown): void {
    void run();
    commandInput()?.focus({ preventScroll: true });
  }

  const block = (n: number, left: number, after: number) => (n > left ? "spent" : n > after ? "cost" : "left");
</script>

{#snippet word(cell: Cell | undefined)}
  {#if cell}<span class={cell[1]}>{cell[0]}</span>{/if}
{/snippet}

{#snippet name(row: FightRow)}
  <span class="mark" aria-hidden="true">{row.target ? "▸" : ""}</span>
  {#if row.handle && !row.target && !fight.over}
    <button class="nm" title="Attack {row.name}" onclick={() => act(() => fight.attack(row))}>{row.name}</button>
  {:else}
    <span class="nm">{row.name}</span>
  {/if}
{/snippet}

<!-- The box is always here, so the rows of the shell stay the same. Without a fight it has no height. -->
<div class="box">
  {#if table}
    <section class="fight" class:over={fight.over} aria-label="Combat prompt">
      <div role="table" aria-label="Fighters">
        {#each table.rows as row, i (row.handle ?? i)}
          <div class="row" class:you={row.you} class:target={row.target} role="row">
            <div class="who" role="cell">{@render name(row)}</div>
            <div role="cell">{@render word(row.hurt)}</div>
            <div role="cell">{@render word(row.state)}</div>
            <div class="stance" role="cell">{@render word(row.stance)} {@render word(row.match)}</div>
            <div class="wounds" role="cell" title={row.wounds}>{row.wounds ?? ""}</div>
          </div>
        {/each}
      </div>
      {#if table.more}<div class="more">{table.more}</div>{/if}
      <div class="foot">
        <span class="head"><span class="sh-label">Next</span></span>
        <span class="next" class:wide={!table.now}>
          <span class:dim={!table.next} title={table.next}>{table.next || table.idle}</span>
          {#if table.undo.length && !fight.over}
            <button class="sh-cmd" onclick={() => act(() => fight.cancel())}>Cancel</button>
          {/if}
        </span>
        {#if table.now}
          <span class="now"><span class="sh-label">Now</span> {table.now}</span>
        {/if}
        <span class="have">
          {#if table.breath}
            {@const { blocks, left, after, say, word: tired } = table.breath}
            <span class="breath">
              <span class="sh-label" aria-hidden="true">Breath</span>
              <span class="blocks" class:low={!!tired} role="img" aria-label={say ?? "Breath"}>
                {#each { length: blocks } as _, n}<i class={block(n + 1, left, after)}></i>{/each}
              </span>
              {#if tired}<span class="bad">{tired}</span>{/if}
            </span>
          {/if}
          {#if table.gun}
            <span class="gun"><span class="sh-label">{table.gun[0]}</span> <span class={table.gun[2]}>{table.gun[1]}</span></span>
          {/if}
        </span>
      </div>
    </section>
  {/if}
</div>

<style>
  .box { container-type: inline-size; min-width: 0; }
  .fight {
    /* Bright enough to read at this size on every theme's ground. */
    --bad: color-mix(in srgb, var(--alert) 80%, #fff);
    --name: color-mix(in srgb, var(--fg) 70%, #fff);
    padding: 0.42rem 0.85rem; border-top: 1px solid var(--border-bright); background: var(--bg-elev);
    font-size: 0.88rem; line-height: 1.5;
  }
  .over { opacity: 0.6; }
  .good { color: var(--gold); }
  .bad { color: var(--bad); }
  .dim, .more { color: var(--fg-dim); }

  /* The same five columns for the rows and for the line under them. */
  .row, .foot { display: grid; grid-template-columns: 24ch 15ch 16ch 27ch minmax(0, 1fr); align-items: center; }
  .row > *, .foot > * { min-width: 0; padding-right: 1ch; }
  .row > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .who { display: flex; color: var(--name); }
  .mark { flex: none; width: 2ch; color: var(--accent-bright); }
  .nm { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  button.nm { padding: 0; border: 0; background: none; color: inherit; font: inherit; text-align: left; cursor: pointer; }
  button.nm:hover, button.nm:focus-visible { background: var(--accent); color: var(--bg-deep); }
  .more { padding-left: 2ch; }

  /* As tall as the button, so nothing moves when that comes and goes. */
  .foot { margin-top: 0.28rem; padding-top: 0.22rem; border-top: 1px solid var(--border); min-height: 30px; }
  .head { padding-left: 2ch; }
  .next { grid-column: 2 / span 2; display: flex; align-items: center; gap: 1ch; white-space: nowrap; }
  .next.wide { grid-column: 2 / span 3; }
  .next > span { min-width: 0; overflow: hidden; text-overflow: ellipsis; }
  .have { display: flex; flex-wrap: wrap; gap: 0 3ch; }
  .now, .breath, .gun { white-space: nowrap; }
  .breath { display: inline-flex; align-items: center; gap: 1ch; }
  .blocks { display: inline-flex; gap: 3px; }
  .blocks i { width: 0.5rem; height: 0.72rem; box-shadow: inset 0 0 0 1px var(--border-bright); }
  .blocks .left { background: var(--fg); box-shadow: none; }
  /* What the next move takes: the frame is lit and the inside is empty. */
  .blocks .cost { box-shadow: inset 0 0 0 1px var(--fg); }
  .low .left { background: var(--bad); }

  @container (max-width: 1040px) {
    .row, .foot { grid-template-columns: 18ch 13ch 15ch 25ch minmax(0, 1fr); }
  }
  /* A phone: the stance of the one they strike at and their own wounds take a second line, and the rest of both is left out. */
  @container (max-width: 760px) {
    .fight { padding: 0.35rem 0.7rem; font-size: 0.8rem; line-height: 1.45; }
    .row { grid-template-columns: 17ch 12ch minmax(0, 1fr); }
    .stance, .wounds { display: none; }
    .target .stance, .you .wounds:not(:empty) { display: block; grid-column: 2 / -1; }
    .foot { display: flex; flex-wrap: wrap; gap: 0 2ch; }
    .foot > * { padding-right: 0; }
    .head { padding-left: 0; }
    .foot .sh-cmd { font-size: 0.66rem; letter-spacing: 0.08em; }
  }
</style>
