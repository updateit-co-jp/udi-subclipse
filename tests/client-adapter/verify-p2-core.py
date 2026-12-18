"""Check that a native JavaHL IU cannot be installed alongside a legacy SVNKit-capable core."""
from argparse import ArgumentParser
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile

parser = ArgumentParser(description=__doc__)
parser.add_argument("--javahl", action="store_true")
parser.add_argument("site")
args = parser.parse_args()
with ZipFile(args.site) as site, ZipFile(BytesIO(site.read("content.jar"))) as metadata:
    units = ET.fromstring(metadata.read("content.xml")).find("units")

cap = "jp.updateit.subclipse.compatibility"
name = "javahl-only-core"


def marker(unit, path, attr, value):
    matches = units.findall(f"unit[@id='{unit}']/{path}[@namespace='{cap}'][@name='{name}']")
    if len(matches) != 1 or matches[0].get(attr) != value:
        raise SystemExit(f"{args.site}: wrong or missing {name} on {unit}")
    return matches[0]


marker("org.tigris.subversion.subclipse.core", "provides/provided", "version", "1.0.0")
if args.javahl:
    req = marker("jp.updateit.subclipse.javahl", "requires/required", "range", "[1.0.0,2.0.0)")
    if req.get("optional") == "true" or req.get("min") == "0" or req.find("filter") is not None:
        raise SystemExit(f"{args.site}: {name} must be required on every platform")
