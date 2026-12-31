"""Fetch the event's Python starter kit into ./kit. Does nothing when a kit is already there.

  python3.9 scripts/get_kit.py

The kit belongs to QuantHacks, so it is not in this repo. This is the public link on the event page.
"""
import hashlib
import io
import os
import sys
import urllib.request
import zipfile

URL = "https://qh-arena-b29c9b1d14360a52.pages.dev/QuantHacks.zip"
TESTED = "b009bf2ff29f5cb7c618b55b24f7f81fea58f150f00fadc3a6ce07ec2b4ac101"     # the copy we tested, 2026-12-31
KIT = os.path.abspath(os.environ.get("KIT_DIR") or
                      os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kit"))


def main():
    if os.path.isfile(os.path.join(KIT, "quanthacks.py")):
        print("starter kit found in %s" % KIT)
        return
    request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    try:
        data = urllib.request.urlopen(request, timeout=30).read()
    except OSError as e:
        sys.exit("Could not fetch %s (%s). Download it from https://quanthacks.devpost.com and unzip it into kit/." % (URL, e))
    if hashlib.sha256(data).hexdigest() != TESTED:
        print("Note: the event has changed its kit since we tested. Results may differ from the README.")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            inside = name.split("/", 1)[1] if "/" in name else ""       # drop the outer QuantHacks/ folder
            path = os.path.abspath(os.path.join(KIT, inside))
            if not inside or name.endswith("/"):
                continue
            if not path.startswith(KIT + os.sep):
                sys.exit("The zip has a file that points outside kit/. Stopped.")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(z.read(name))
    print("starter kit saved in %s" % KIT)


if __name__ == "__main__":
    main()
