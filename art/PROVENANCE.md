# Asset provenance

Every shipped asset gets one row here: where it came from, its license, what made it, and whether AI generation was
involved. **Steam's content survey asks about AI-generated content, and this file is how we answer it.**

A row is added in the same change that adds the asset. "Original" means we made it ourselves; there is no third-party
license involved.

| Asset | Source | License | Made with | AI? | Notes |
|---|---|---|---|---|---|
| `content/models/yard_kit.glb` | `art/scripts/yard_kit.py` | Original | Blender 5.2, headless script | No | The yard's kit: a floor of slabs, a wooden crate, a red and a blue steel drum, a concrete wall, pillar and road barrier, a target's stand and plate, and a pistol, each a named mesh a record places by name, and inside it the six pictures its materials read (concrete, boards and grain, each grey and multiplied by a material's colour, two normal maps, and how rough paint and steel are), painted by the script from noise it makes itself. Nothing downloaded. Deterministic: two runs are byte-identical (cmp-checked) |
| `content/textures/*.png` | `art/scripts/yard_kit.py` | Original | Blender 5.2, headless script | No | `slabs` and `planks`, each with its normal map, which the yard's records paint the floor and the blue crate with: painted as the kit's own pictures are. Nothing downloaded. Deterministic: two runs are byte-identical (cmp-checked) |
| `content/sounds/*.wav` | `art/scripts/sounds.py` | Original | Python 3, its own library alone | No | Four footsteps, a jump, a landing, a shot and a steel plate's ring, made from sines and filtered noise: simple ones, to be replaced by recordings. No recording, nothing downloaded. Deterministic: two runs are byte-identical (shasum-checked) |
