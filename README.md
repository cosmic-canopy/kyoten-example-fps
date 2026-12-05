# kyoten FPS example

A first-person shooter built on [kyoten](https://kyotenengine.com), and a starting point for your own: the kyoten
engine manager offers each example as a project you can download and build on. It consumes the engine the way any
game would, so the engine is exercised from the outside and never shaped around one game.

**Status: A1, the hello cube.** A white cube at the origin turns about its vertical axis at 2 radians a second, and
faster while the up arrow or a pad's right shoulder is held. The engine supplies everything else: the window or the
page's canvas, the camera 4 m back, the sun and the ambient light, the cube's lit material, and player 1 on the
keyboard and the first pad pressed. The same code runs natively and in the browser. Next comes A2, the level, then
B, the replay (`docs/design/examples.md` in the kyoten repository).

## What the game writes

Fifteen lines, in five files. kyoten holds them to that count, and to the size of the web build, as the hello cube's
milestone (KYR-14):

| File | What it says |
|---|---|
| `src/app.kama` | `main`, which calls the `run` kyoten generates beside it |
| `src/cube/cube.kama` | `Spin`, a component, and `turn`, a processor: each step it turns the cube by its rate, and adds to the rate while `faster` is held |
| `src/cube/cube.records.json` | `turn` runs in the Update phase; `faster` is a digital action |
| `content/cube.records.json` | the `cube` prefab: a box `Mesh`, `Spin` at 2, driven by player 1; and `faster`'s bindings |
| `content/scenes/hello/zone.0.0.records.json` | the scene's one zone, which places the cube |

The files carry no comments, since every non-blank line counts. `lines.json` and `web-size.json` are the two
records: the count and the web code's size the game last had, and why.

## Building it today

**Each kyoten example is its own repository.** The engine is not published yet, so this one depends on it by path
(`"kyoten": { "path": "../../../engine" }`) and builds **inside a kyoten checkout, as `examples/games/fps`**, with the
packages the engine depends on by path cloned beside kyoten (`kama-window`, `kama-gpu`, `kama-image`,
`kama-graphics`). kyoten's `.gitignore` leaves `examples/games/` out, so examples never weigh on an engine-only
checkout.

A game builds through the `kyoten` tool, which writes the game's generated code from its records, then runs kama:

```sh
git clone https://github.com/cosmic-canopy/kyoten.git kyoten
cd kyoten
git clone https://github.com/cosmic-canopy/kyoten-example-fps.git examples/games/fps
kama pkg install kama_workspace.json
kama build tools/kyoten/kama.json -o tools/kyoten/out/kyoten
kama pkg install examples/games/fps/kama.json
tools/kyoten/out/kyoten run examples/games/fps/kama.json --kama "$(command -v kama)"                     # a window
tools/kyoten/out/kyoten run examples/games/fps/kama.json --kama "$(command -v kama)" --target WASM         # a page
```

Natively the program needs wgpu-native's library on `PATH`, and on Windows DXC's `dxcompiler.dll` beside it, as
kyoten's `AGENTS.kyoten.md` § Build says. After `--`, a run takes kyoten's options: `--no-window` draws with no
window, `--fixed-fps 60 --quit-after 30` runs 30 frames of exactly a 60th of a second, and `--write-frame <file>`
writes the last one as a PNG.

Once the engine is published, an example depends on a released engine version, and the engine manager hands out a
standalone copy (`docs/design/version-manager.md` in kyoten).

Licensed under either of [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your option.
