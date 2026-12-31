# kyoten FPS example

A first-person shooter built on [kyoten](https://kyotenengine.com), and a starting point for your own: the kyoten
engine manager offers each example as a project you can download and build on. It consumes the engine the way any
game would, so the engine is exercised from the outside and never shaped around one game.

**Status: the player walks a yard of modelled props and shoots at steel targets, and is heard to.** You stand in a yard,
a green floor with a blue crate ahead, walled in concrete, wooden crates stacked to one side and red drums to the other,
and walk it in first person: W, A, S and D or a pad's left stick move you, the mouse or the right stick turns you and
looks up and down, and Space or a pad's South jumps. The left mouse button or a pad's right trigger fires, one shot a
press, where the white dot is: a target's yellow plate falls, rings and stands again two seconds later, and a loose
crate or drum is shoved, as it is when you walk into it. The crate stops you, and so does the ground. Physics is
kyoten's, with Jolt behind it, which the game names in one record and never imports. The same code runs natively and in
the browser. The camera rides the player's head, a child of its entity 1.6 m above its feet: the body turns, and the
head tilts, short of straight up and down. Its feet are heard: a footstep for each 1.8 m walked, the jump and the
landing, simple sounds the game's own script makes, to be replaced by recordings. The props are the yard's kit, one glTF
file modelled by the game's own Blender script, each piece a mesh a record places by name, and each collides as the mesh
it is drawn with: a wall and a pillar as their triangles, a crate, a drum and a barrier as their convex hull. What comes
after is in kyoten's repository, `docs/design/examples.md`. The hello cube this repository started as lives in kyoten
now, `templates/hello-cube`.

## What the game writes

| File | What it says |
|---|---|
| `src/app.kama` | `main`, which calls the `run` kyoten generates beside it |
| `src/fps.records.json` | the game's physics backend: `kyoten::physics::Physics` is `physics_jolt::Jolt`; and its collision matrix, `Shot`, which a shot is cast as and which meets everything in the yard |
| `src/player/player.kama` | `Walker`, a component: how fast the player walks, jumps, falls and turns. `walk`, a processor: each step the look turns the body, and the character is asked for its velocity, move along the way the body faces, the fall carried from the physics module's answer, and a jump from the ground. `Head`, a component: how far the head tilts for each unit of look, how far up and down it may, and its pitch. `tilt`, a processor: each step the look tilts the head, its pitch held within its limit |
| `src/player/feet.kama` | `Feet`, a component: the sounds of a footstep, a jump and a landing, and how far apart the footsteps are. `tread`, a processor: each step, once physics has moved the player, it asks for the sound of what their feet did, at their feet |
| `src/player/gun.kama` | `Gun`, a component: the head it shoots from, the collision layer a shot is cast as, how far it reaches, how hard it shoves and its sound. `shoot`, a processor: each step the trigger is pressed, a ray from the head straight ahead, and what it meets first is sent a `Hit` and a push |
| `src/targets/plate.kama` | `Hit`, a component a shot sends to what it struck. `Plate`, a component: the seconds a target's plate takes to fall, lies there and takes to rise, and its ring. `topple`, a processor: a plate struck rings, falls back about its hinge and stands again |
| `src/targets/targets.records.json` | of two hits in one step one is delivered; a plate holds a `Hit`; and `topple` runs in Update |
| `src/player/player.records.json` | `walk` and `tilt` run in the Update phase, and `tread` and `shoot` in Constraints, after the physics module has moved the player; `move` and `look` are two-axis actions, `look` a delta, and `jump` and `fire` digital ones |
| `content/fps.records.json` | the app's title and what every world starts with, the engine's sun; the `block` prefab, a box that is drawn and collides; the kit's prefabs, `crate`, `barrel`, `wall`, `pillar` and `barrier`, two of them loose too, lighter and moved by physics, and `target`, a stand and the plate hinged on it, each a mesh of `models/yard_kit.glb` by name, which it collides as too, its `Collider` a `ConvexHull` or a `TriangleMesh`; the `player` prefab, a character driven by player 1, the cursor locked, and its child `head`, 1.6 m up, which carries the camera and tilts, and on it the gun, drawn small and near so that no wall it stands against hides it, and the dot, a crosshair until kyoten has a HUD; the three sounds the player's feet make, a footstep one of four files at a slightly different pitch and level each time, the shot and the plate's ring; and the four actions' bindings |
| `content/scenes/yard/zone.0.0.records.json` | the yard's one zone: the floor and the crate, each a `block` sized and coloured where it is placed, the player a metre up, the kit's 36 pieces, six of them loose, and four targets |
| `content/models/yard_kit.glb` | the yard's kit, written by `art/scripts/yard_kit.py`: ten pieces, each a named mesh, with the pictures they are painted with |
| `art/scripts/yard_kit.py` | the kit's Blender script, run headless, deterministic: `blender -b --factory-startup -P art/scripts/yard_kit.py`. The gate needs no Blender, since the file it writes is committed |
| `content/sounds/*.wav` | the player's sounds, its gun's and the plate's, written by `art/scripts/sounds.py` |
| `art/scripts/sounds.py` | the sounds' script, deterministic: `python3 art/scripts/sounds.py` |
| `art/PROVENANCE.md` | each asset's source, license, what made it, and whether AI generation was involved |

`lines.json` and `web-size.json` are the two records: the count of the game's own lines and the web code's size it
last had, and why. kyoten's gate holds the game to both, and plays it by script: `--input` hands a run a keyboard, a
mouse and a pad, so its cases walk, jump and turn with no person and no window, and listen to its footsteps in the
sound it writes.

## Building it today

**Each kyoten example is its own repository.** The engine is not published yet, so this one depends on it by path
(`"kyoten": { "path": "../../../engine" }`) and builds **inside a kyoten checkout, as `examples/games/fps`**, with the
packages the engine depends on cloned beside kyoten (`kama-window`, `kama-gpu`, `kama-graphics`,
`kama-audio`, `kama-jolt`). kyoten's `.gitignore` leaves `examples/games/` out, so examples never weigh on an engine-only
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
window, `--fixed-fps 60 --quit-after 30` runs 30 frames of exactly a 60th of a second, `--write-frame <file>`
writes the last one as a PNG, `--write-sound <file>` writes what the run sounded like as a WAV, heard by nobody, and
`--input 30:keyboard.KeyW=1,90:keyboard.KeyW=0` holds W from frame 30 to frame 90.

A debug build compiles Jolt optimized (`"debug": { "optimize": ["@kama/jolt"] }` in `kama.json`), since at `-O0` it
steps about three times slower; the game's own code stays at `-O0` for the debugger.

Once the engine is published, an example depends on a released engine version, and the engine manager hands out a
standalone copy (`docs/design/version-manager.md` in kyoten).

**A build of this game holds other people's code,** and their notices go with any copy of it you hand out: Jolt
Physics and joltc (both MIT), since the game names Jolt as its physics backend, in kyoten's
`physics_jolt/THIRD-PARTY-NOTICES.md`, and musl's math functions, as every program on kyoten does, in kyoten's
`engine/THIRD-PARTY-NOTICES.md`. This repository holds none of that code itself.

Licensed under either of [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your option.
