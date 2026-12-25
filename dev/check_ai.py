"""One-command check that the Claude reader is on.

1. Put your key in a file named .env next to app.py:   ANTHROPIC_API_KEY=sk-ant-...
2. Run:   python dev/check_ai.py

Gawah works on OCR alone without a key; this just tells you whether the AI reader is live.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

env = ROOT / ".env"
if env.exists():
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

from gawah import brain  # noqa: E402

if not os.environ.get("ANTHROPIC_API_KEY"):
    print("AI reader OFF: no key. Add ANTHROPIC_API_KEY=... to a .env file next to app.py.")
    print("Gawah still works — it uses the on-device OCR reader alone.")
    sys.exit(0)

saved = json.loads((ROOT / "data/readings.json").read_text(encoding="utf-8"))
text = next(iter(saved.values()))
out = brain.read_notice(text)
if out and out["numbers"]:
    print(f"AI reader ON. From one letter it read {len(out['numbers'])} payment numbers:")
    print("  ", out["numbers"][:6])
    print("These still pass the amount + date check before they count, so the key only helps recall.")
else:
    print("Key is set but the call returned nothing usable.")
    print("Check the key is valid and has credit. Gawah falls back to OCR meanwhile, so the app is fine.")
