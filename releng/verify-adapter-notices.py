"""Verify the two third-party svnClientAdapter artifacts in a built update site."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile


EPL = "about_files/epl-v10.html"
EPL_SHA256 = "4fd64aeed340d62a64a8da4b371efe0f6d0d745f4d2dbefacba86c646d36bc72"
LICENSE = "about_files/svnclientadapter-LICENSE.txt"
LICENSE_SHA256 = "b40930bbcf80744c86c46a12bc9da056641d722716c378f5659b9e555ef833e1"
BASE = "org.tigris.subversion.clientadapter"
JAVAHL = "jp.updateit.subclipse.javahl"
# The Eclipse bundle versions differ from the versions of the nested libraries.
ADAPTERS = {
    BASE: (
        "lib/adapter-base-1.10.0.jar", "adapter-base:1.10.0",
        "a6a52ea29d3ad6ed112f0d0f12c886472768daf8/base",
        "86e897921ee4fac28775d2742180391dc9769b699e5ad6f401106741ffbfd05d",
    ),
    JAVAHL: (
        "lib/adapter-javahl.jar", "adapter-javahl:1.9.4",
        "46a8fce5b3d75c561dfd1e93aae3a4206b0d0492/javahl",
        "254446203333734b06e2ff3ddb49c4b943741ea8bde7ef68bb2f45cd519d50d1",
    ),
}


def read_once(archive, path, bundle):
    if archive.namelist().count(path) != 1:
        raise SystemExit(f"{bundle}: expected exactly one {path}")
    return archive.read(path)


def verify(site, javahl):
    with ZipFile(site) as archive:
        for bundle, (path, version, source, digest) in ADAPTERS.items():
            matches = [name for name in archive.namelist()
                       if name.startswith(f"plugins/{bundle}_") and name.endswith(".jar")]
            expected = 1 if bundle == BASE or javahl else 0
            if len(matches) != expected:
                raise SystemExit(f"{site}: expected {expected} {bundle} bundle(s)")
            if not matches:
                continue
            with ZipFile(BytesIO(archive.read(matches[0]))) as plugin:
                for filename, checksum in ((path, digest), (LICENSE, LICENSE_SHA256),
                                           (EPL, EPL_SHA256)):
                    data = read_once(plugin, filename, bundle)
                    if sha256(data).hexdigest() != checksum:
                        raise SystemExit(f"{bundle}: unexpected SHA-256 for {filename}")
                about = read_once(plugin, "about.html", bundle).decode("ascii")
                for item in (f"org.tigris.svnclientadapter:{version}", path, digest,
                             f'href="{EPL}"', f'href="{LICENSE}"',
                             f'href="https://github.com/subclipse/svnclientadapter/tree/{source}"'):
                    if item not in about:
                        raise SystemExit(f"{bundle}: missing {item} in about.html")
                print(f"{bundle}: {version} and license match their notices")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--javahl", action="store_true", help="expect the JavaHL candidate site")
    parser.add_argument("site", help="p2 update site ZIP")
    args = parser.parse_args()
    verify(args.site, args.javahl)
