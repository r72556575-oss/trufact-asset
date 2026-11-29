#!/usr/bin/env python3
"""Start a new film from a style's worked example.
  python3 scripts/new_film.py <water|documentary|stickman|empire> <folder>
Creates <folder>/film.py wired to this skill. Edit film.py, then: python3 film.py storyboard"""
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
if len(sys.argv) < 3 or sys.argv[1] not in ("water", "documentary", "stickman", "empire"): sys.exit(__doc__)
style, folder = sys.argv[1], Path(sys.argv[2]); folder.mkdir(parents=True, exist_ok=True)
src = (SKILL / "examples" / f"{style}_demo.py").read_text(encoding="utf-8").splitlines()
src = [f'SKILL = Path(r"{SKILL}")' if l.startswith("SKILL = ") else l for l in src]
(folder / "film.py").write_text("\n".join(src) + "\n", encoding="utf-8")
print(f"created {folder / 'film.py'} from the {style} example. Next: python3 {folder / 'film.py'} storyboard")
