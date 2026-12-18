"""F4 symlink sub-claim: copy of _write_table logic (src/sionna/sys/phy_abstraction.py:363-372), run on Linux (WSL)."""
import json, os, shutil, tempfile, uuid

def _write_table(table, filename):  # verbatim logic copy
    filename_tmp = f"{filename}.{uuid.uuid4().hex}.tmp"
    try:
        with open(filename_tmp, "x", encoding="utf-8") as file:
            json.dump(table, file, indent=6)
        if os.path.isfile(filename):
            shutil.copymode(filename, filename_tmp)
        os.replace(filename_tmp, filename)
    finally:
        if os.path.exists(filename_tmp):
            os.remove(filename_tmp)

d = tempfile.mkdtemp()
tgt = os.path.join(d, "real.json"); lnk = os.path.join(d, "link.json")
open(tgt, "w").write('{"old": 1}')
os.symlink(tgt, lnk)
_write_table({"new": 2}, lnk)
print("islink(link) after:", os.path.islink(lnk), "| target content:", open(tgt).read(), "| link content:", open(lnk).read()[:30].replace("\n", ""))
# control: plain open(..,'w') writes through the link
os.remove(lnk); os.symlink(tgt, lnk)
with open(lnk, "w") as f: json.dump({"new": 3}, f)
print("CONTROL open(link,'w'): islink:", os.path.islink(lnk), "| target content:", open(tgt).read())
