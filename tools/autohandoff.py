"""Arms, claims and disarms auto-handoff topics for the portal's cycle engine and for a resume
(`[portal.cycle] autohandoff` and `[handoff] autohandoff` in turbine.toml). Runs under the
interpreter that has Turbine, as the portal does, from the checkout it acts on.

    python tools/autohandoff.py arm|claim|disarm|status [topic]
"""

import sys

from turbine import autohandoff

if __name__ == "__main__":
    sys.exit(autohandoff.main())
