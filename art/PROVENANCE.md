# Asset provenance

Every shipped asset gets one row here: where it came from, its license, what made it, and whether AI generation was
involved. **Steam's content survey asks about AI-generated content, and this file is how we answer it.**

A row is added in the same change that adds the asset. "Original" means we made it ourselves; there is no third-party
license involved.

| Asset | Source | License | Made with | AI? | Notes |
|---|---|---|---|---|---|
| `content/models/yard_kit.glb` | `art/scripts/yard_kit.py` | Original | Blender 5.2, headless script | No | The yard's kit: a floor of slabs, a wooden crate, a red and a blue steel drum, a concrete wall, pillar and road barrier, each a named mesh a record places by name, coloured by material factors alone and UV-mapped for a later texture. No textures, nothing downloaded. Deterministic: two runs are byte-identical (cmp-checked) |
| `content/sounds/*.wav` | `art/scripts/sounds.py` | Original | Python 3, its own library alone | No | Four footsteps, a jump and a landing, made from sines and filtered noise: simple ones, to be replaced by recordings. No recording, nothing downloaded. Deterministic: two runs are byte-identical (shasum-checked) |
