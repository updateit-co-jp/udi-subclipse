"""Package the Subclipse core feature for Eclipse dropins."""

import argparse
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent.parent
CORE = "org.tigris.subversion.subclipse"


def jar_entries(site, folder):
    return {
        Path(entry).name.split("_", 1)[0]: entry
        for entry in site.namelist()
        if entry.startswith(folder + "/") and entry.endswith(".jar")
    }


def included_plugins(site, entry):
    with ZipFile(BytesIO(site.read(entry))) as jar:
        feature = ElementTree.fromstring(jar.read("feature.xml"))
    return {plugin.attrib["id"] for plugin in feature.findall("plugin")}


def package_dropins(update_site, output):
    with ZipFile(update_site) as site:
        core_feature = jar_entries(site, "features")[CORE]
        core_plugins = included_plugins(site, core_feature)
        plugins = jar_entries(site, "plugins")
        output.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
            for entry in [core_feature, *(plugins[bundle] for bundle in sorted(core_plugins))]:
                archive.writestr("subclipse/eclipse/" + entry, site.read(entry))
            archive.write(ROOT / "LICENSE.md", "subclipse/LICENSE.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("update_site", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    package_dropins(args.update_site, args.output)
