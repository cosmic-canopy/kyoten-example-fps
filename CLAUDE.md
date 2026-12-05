# kyoten FPS example

An example game, and its own repository. It normally sits at `examples/games/fps` inside a kyoten checkout, so kyoten's
`CLAUDE.md`, `AGENTS.md` and `AGENTS.kyoten.md` (three directories up) apply here too: read `../../../AGENTS.kyoten.md` and
`../../../docs/REFERENCE.md` first.

- The engine never special-cases this game. When the game needs something the engine lacks, the engine gains a
  pattern every game can use, recorded in kyoten's design docs, and the game uses it from the outside.
- Build through kyoten's tool, which generates the game's code from its records before kama runs (kama alone cannot
  resolve the generated imports, kyoten's KY-28): `kama pkg install kama.json`, then
  `../../../tools/kyoten/out/kyoten run kama.json --kama <kama>`.
- It is A1, the hello cube (kyoten's KYR-14). kyoten's `tools/test.sh` holds its two records: `lines.json`, its own
  non-blank lines, comments included (so the files carry none), and `web-size.json`, its web code as a player gets it.
  Each is raised only with a written reason, by kyoten's `tools/update-lines.sh` and `tools/update-web-size.sh`, and
  committed here.
- A kama gap found here is recorded in kyoten's `docs/KAMA_GAPS.md`.
