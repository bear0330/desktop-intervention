import json
import os
import sys
import time
from pathlib import Path


if __name__ == "__main__":
    with Path(os.environ["DESKTOP_INTERVENTION_TEST_ALERT_LOG"]).open("a", encoding="utf-8") as output:
        output.write(json.dumps(sys.argv[1:], ensure_ascii=False) + "\n")

    if sys.argv[1] != "win":
        time.sleep(10)
