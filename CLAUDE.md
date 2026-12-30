# kyoten FPS example

An example game, and its own repository. It normally sits at `examples/games/fps` inside a kyoten checkout, so kyoten's
`CLAUDE.md`, `AGENTS.md` and `AGENTS.kyoten.md` (three directories up) apply here too: read `../../../AGENTS.kyoten.md` and
`../../../docs/REFERENCE.md` first.

- The engine never special-cases this game. When the game needs something the engine lacks, the engine gains a
  pattern every game can use, recorded in kyoten's design docs, and the game uses it from the outside.
- Build through kyoten's tool, which generates the game's code from its records before kama runs (kama alone cannot
  resolve the generated imports, kyoten's KY-28): `kama pkg install kama.json`, then
  `../../../tools/kyoten/out/kyoten run kama.json --kama <kama>`.
- It is the FPS demo, at the first slice's step 12: a player on kyoten's physics, Jolt named as its backend in
  `src/fps.records.json`. The game never imports Jolt. kyoten's tool tests play it by script
  (`tools/kyoten/tests/src/example_tests.kama`): add a case there, red first, for anything the player gains,
  and one that listens (`--write-sound`) for anything it sounds.
- kyoten's `tools/test.sh` holds its two records: `lines.json`, its own non-blank lines, comments included, and
  `web-size.json`, its web code as a player gets it, the page's audio program among it. Each is raised only with a
  written reason, by kyoten's `tools/update-lines.sh` and `tools/update-web-size.sh`, and committed here. Neither is a
  budget: a raise is never refused.
- A kama gap found here is recorded in kyoten's `docs/KAMA_GAPS.md`.
