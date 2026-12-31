"""The demo's sounds, made from arithmetic alone: the player's four footsteps, a jump and a landing, its gun's shot,
and a steel plate struck; simple ones, to be replaced by recordings. Python 3's own library and nothing else. From the
game's folder: `python3 art/scripts/sounds.py`

Each is one channel of 16-bit samples at 48 kHz, the mixer's own rate. A foot on the ground is a low knock that drops in
pitch as it dies away, and a scrape of filtered noise; each footstep has its own knock, scrape and timing, so a walk does
not sound like one file repeated. The shot is a crack of bright noise over a deep thump, then a short rumble; the plate
rings as a free steel plate does, its partials out of tune with one another, the high ones gone first. The noise is
seeded, so two runs write the same bytes.
"""
import math, random, struct
from pathlib import Path

RATE = 48000
OUT = Path(__file__).resolve().parents[2] / "content" / "sounds"


def silence(seconds):
    return [0.0] * int(seconds * RATE)


def knock(into, at, high, low, seconds, level):
    """A sine that falls from `high` Hz to `low` as it dies away, `seconds` the time it takes to fall to a thousandth."""
    phase = 0.0
    start = int(at * RATE)
    for i in range(min(int(seconds * RATE), len(into) - start)):
        t = i / RATE
        done = t / seconds
        phase += 2 * math.pi * (low + (high - low) * math.exp(-8 * done)) / RATE
        into[start + i] += level * math.sin(phase) * math.exp(-6.9 * done) * min(1.0, t / 0.001)


def scrape(into, at, below, above, seconds, level, rise, noise):
    """Noise kept between `above` and `below` Hz by a one-pole filter each, which swells for `rise` seconds, then dies away."""
    keep_low = 1 - math.exp(-2 * math.pi * below / RATE)
    keep_high = 1 - math.exp(-2 * math.pi * above / RATE)
    smooth = slow = 0.0
    start = int(at * RATE)
    for i in range(min(int(seconds * RATE), len(into) - start)):
        t = i / RATE
        smooth += keep_low * (noise.uniform(-1, 1) - smooth)
        slow += keep_high * (smooth - slow)
        swell = t / rise if t < rise else math.exp(-6.9 * (t - rise) / (seconds - rise))
        into[start + i] += level * (smooth - slow) * swell


def write(name, samples, peak):
    """The samples scaled so that the loudest is `peak`, faded out over their last 5 ms, as a WAV."""
    loudest = max(abs(s) for s in samples)
    fade = int(0.005 * RATE)
    n = len(samples)
    data = b"".join(struct.pack("<h", round(32767 * peak * s / loudest * min(1.0, (n - 1 - i) / fade)))
                    for i, s in enumerate(samples))
    head = struct.pack("<HHIIHH", 1, 1, RATE, RATE * 2, 2, 16)
    body = b"WAVEfmt " + struct.pack("<I", len(head)) + head + b"data" + struct.pack("<I", len(data)) + data
    (OUT / f"{name}.wav").write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)


def step(number, high, low, toe, below):
    """A footstep: the heel's knock and scrape, then the toe's, softer, `toe` seconds later."""
    noise = random.Random(number)
    s = silence(0.16)
    knock(s, 0.0, high, low, 0.09, 1.0)
    scrape(s, 0.0, below, 250, 0.07, 1.1, 0.002, noise)
    knock(s, toe, high * 1.25, low * 1.2, 0.06, 0.35)
    scrape(s, toe, below * 1.4, 500, 0.09, 0.7, 0.012, noise)
    write(f"step_{number}", s, 0.5)


def jump():
    """Both feet pushing off: a scrape that swells, and a light knock as they leave."""
    noise = random.Random(11)
    s = silence(0.2)
    scrape(s, 0.0, 2600, 350, 0.2, 1.0, 0.05, noise)
    knock(s, 0.045, 170, 95, 0.09, 0.5)
    write("jump", s, 0.45)


def land():
    """Both feet coming down a moment apart, heavier and lower than a step."""
    noise = random.Random(12)
    s = silence(0.24)
    knock(s, 0.0, 130, 52, 0.2, 1.0)
    scrape(s, 0.0, 1500, 150, 0.14, 1.2, 0.002, noise)
    knock(s, 0.022, 150, 60, 0.16, 0.6)
    scrape(s, 0.03, 2400, 400, 0.2, 0.5, 0.02, noise)
    write("land", s, 0.8)


def shot():
    """The gun: a crack, the thump under it, and the rumble it leaves."""
    noise = random.Random(21)
    s = silence(0.45)
    scrape(s, 0.0, 9000, 900, 0.05, 1.6, 0.0008, noise)
    knock(s, 0.0, 260, 55, 0.16, 1.1)
    scrape(s, 0.004, 1400, 120, 0.4, 0.9, 0.003, noise)
    write("shot", s, 0.8)


def ring():
    """A steel plate struck: each partial a free plate's, by its ratio to the lowest, dying away faster the higher it is."""
    noise = random.Random(22)
    s = silence(2.2)
    scrape(s, 0.0, 8000, 2000, 0.02, 0.5, 0.0005, noise)
    for ratio, level, seconds in ((1.0, 1.0, 2.2), (1.73, 0.6, 1.6), (2.33, 0.55, 1.2), (3.91, 0.35, 0.7), (5.95, 0.25, 0.4)):
        knock(s, 0.0, 640 * ratio, 640 * ratio, seconds, level)
    write("ring", s, 0.8)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    step(1, 150, 72, 0.060, 1700)
    step(2, 138, 66, 0.068, 1500)
    step(3, 160, 77, 0.055, 1950)
    step(4, 144, 70, 0.064, 1800)
    jump()
    land()
    shot()
    ring()
