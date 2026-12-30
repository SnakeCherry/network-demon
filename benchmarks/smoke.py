"""Run one synthetic inference without requiring a listening socket."""
import json
import subprocess
import sys
from the_networker.intent import messages, validate, SCHEMA

NOTE = "John Lee, sorry Jon Lee. He joined Barclays from HSBC. Research him but don't reach out."

if __name__ == "__main__":
    prompt = "\n".join(m["content"] for m in messages(NOTE, None))
    output = subprocess.check_output([
        sys.argv[1], "-m", sys.argv[2], "-ngl", "0", "-dev", "none",
        "-c", "2048", "-t", "6", "--jinja", "-cnv", "-st", "--simple-io", "--no-display-prompt",
        "--reasoning", "off", "--temp", "0", "-n", "256", "-j", json.dumps(SCHEMA),
        "-p", prompt], text=True, timeout=180)
    print(output)
    raw, _ = json.JSONDecoder().raw_decode(output[output.index("{"):])
    print(validate(NOTE, raw))
