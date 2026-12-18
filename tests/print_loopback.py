"""Submit one generated PDF to a local CUPS queue in the disposable CI container."""
import os
from pathlib import Path
import socket
import subprocess as sp
import tempfile

QUEUE = "KLART_TEST"


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true" or not Path("/.dockerenv").exists():
        raise SystemExit("Only run in an ephemeral CI container")
    with tempfile.TemporaryDirectory() as work, socket.socket() as sock:
        note = Path(work) / "prov.txt"
        note.write_text("KLART OS\nÅÄÖ\n", encoding="utf-8")
        pdf = sp.check_output(["cupsfilter", "-i", "text/plain", "-m", "application/pdf", note])
        assert pdf.startswith(b"%PDF-") and b"%%EOF" in pdf[-128:]
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        sock.settimeout(25)
        address = f"socket://127.0.0.1:{sock.getsockname()[1]}?waiteof=false"
        sp.run(["lpadmin", "-p", QUEUE, "-E", "-v", address, "-m", "raw"], check=True)
        try:
            sp.run(["lp", "-d", QUEUE, "-o", "raw", "-"], input=pdf, check=True)
            with sock.accept()[0] as client:
                client.settimeout(10)
                with client.makefile("rb") as stream:
                    assert stream.read(len(pdf) + 1) == pdf
            print("PASS CUPS text to PDF and byte-exact delivery to a loopback printer")
        finally:
            sp.run(["lpadmin", "-x", QUEUE], check=True)


if __name__ == "__main__":
    main()
