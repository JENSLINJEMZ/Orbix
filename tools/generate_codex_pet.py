"""Generate the bundled Codex companion artwork."""
from pathlib import Path

from app.pet_art import pet_frame


def main():
    folder = Path(__file__).resolve().parent.parent / "pets" / "codex" / "processed"
    folder.mkdir(parents=True, exist_ok=True)
    states = {"main": ("idle", [0]), "jump": ("jump", [0, 1, 2, 3, 2, 1]),
              "brows": ("research", [0, 1, 2, 3]), "confise": ("looking", [0]),
              "speaking": ("speaking", [0, 1, 2, 1]), "listening": ("listening", [0])}
    for name, (state, phases) in states.items():
        frames = [pet_frame(phase, state) for phase in phases]
        frames[0].save(folder / (name + ".webp"), format="WEBP", lossless=True,
                       save_all=len(frames) > 1, append_images=frames[1:], duration=100 if name == "jump" else 180,
                       loop=0)


if __name__ == "__main__":
    main()
