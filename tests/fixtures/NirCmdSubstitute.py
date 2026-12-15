import json
import os
import sys
import time
from pathlib import Path


if __name__ == "__main__":
    logPath = Path(os.environ.get("DESKTOP_INTERVENTION_TEST_ALERT_LOG", str(Path(sys.executable).parent / "alerts.jsonl")))
    with logPath.open("a", encoding="utf-8") as output:
        output.write(json.dumps(sys.argv[1:], ensure_ascii=False) + "\n")

    if sys.argv[1] == "beep":
        time.sleep(int(sys.argv[3]) / 1000)
    elif sys.argv[1] != "win":
        time.sleep(10)
