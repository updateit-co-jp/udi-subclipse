#!/usr/bin/env bash
# Install the actual site ZIP on fresh Linux x86_64 platforms with the same JDK.
set -euo pipefail
if [[ -n "${ECLIPSE_ARCHIVES:-}" ]]; then ECLIPSE_ARCHIVES=$(realpath "$ECLIPSE_ARCHIVES"); fi
dropins=${1:+$(realpath "$1")}
cd "$(dirname "$0")/.."
project=$PWD
site=$(python3 -c 'from pathlib import Path; site, = Path("releng/update-site/target").glob("*.zip"); print("jar:" + site.resolve().as_uri() + "!/")')
feature=org.tigris.subversion.subclipse.feature.group
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT

platform() {
    local version=$1 build=$2 digest=$3
    local file=eclipse-platform-$version-linux-gtk-x86_64.tar.gz
    local url=https://archive.eclipse.org/eclipse/downloads/drops4/R-$version-$build/$file
    if [[ -n "${ECLIPSE_ARCHIVES:-}" ]]; then
        cp "$ECLIPSE_ARCHIVES/$file" "$scratch/$file"
    else
        curl -fsSL --retry 3 "$url" -o "$scratch/$file"
    fi
    echo "$digest  $scratch/$file" | sha512sum -c -
    mkdir "$scratch/$version"
    tar -xzf "$scratch/$file" -C "$scratch/$version"
    cd "$scratch/$version/eclipse"
}

director() {
    java -Duser.home="$scratch" -jar plugins/org.eclipse.equinox.launcher_*.jar \
        -nosplash -nl en -application org.eclipse.equinox.p2.director "$@"
}

# No external repository: p2 must not upgrade the IDE during this test.
platform 4.35 202502280140 ccdb89048e668a1c36d422ddf1978d3f06f496ad78366733f370a1f4b7d7efcac8283f0299e21690bce780baa29ebbed786d6de2871609d9ffda2ac78a3f80c5
if director -repository "$site" -installIU "$feature" >"$scratch/old.log" 2>&1; then
    echo 'Unexpected install on 4.35' >&2
    exit 1
fi
cat "$scratch/old.log"
grep -E 'org\.eclipse\.platform\.feature\.group.*4\.36\.0' "$scratch/old.log"

platform 4.36 202505281830 cbd9055e959bd951d0cc52d9511db7ce6409618e4cba06a7f8f8f043510f3fd6ce2ddc846e8db5a52f79c941b41db6e78ed249bb4355999f22999f2ac9d6a67d
if [[ -n "$dropins" ]]; then cp -a "$PWD" "$scratch/dropins"; fi
director -repository "$site" -installIU "$feature"
director -listInstalledRoots | grep -F "$feature/"

with_javahl=${WITH_JAVAHL:-false}
if [[ "$with_javahl" == true ]]; then
    javahl_site=$(
        cd "$project"
        python3 -c 'from pathlib import Path; site, = Path("releng/javahl-site/target").glob("*.zip"); print("jar:" + site.resolve().as_uri() + "!/")'
    )
    javahl_feature=jp.updateit.subclipse.javahl.linux.feature.group
    director -repository "$javahl_site" -installIU "$javahl_feature"
    director -listInstalledRoots | grep -F "$javahl_feature/"
fi

# Exercise activation in the freshly provisioned 4.36 installation only. The
# probe is not part of the update site and has no dependency on Subclipse UI.
probe="$scratch/probe"
mkdir "$probe"
javac -proc:none -classpath 'plugins/*' -d "$probe" "$project/releng/tests/CoreStartupTest.java"
cat >"$probe/manifest" <<'EOF'
Manifest-Version: 1.0
Bundle-ManifestVersion: 2
Bundle-SymbolicName: jp.updateit.coretest;singleton:=true
Bundle-Version: 1.0.0
Require-Bundle: org.eclipse.core.runtime,org.eclipse.equinox.app,
 org.tigris.subversion.clientadapter
Import-Package: org.osgi.framework

EOF
cat >"$probe/plugin.xml" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<?eclipse version="3.4"?>
<plugin>
  <extension id="check" point="org.eclipse.core.runtime.applications">
    <application><run class="startup.CoreStartupTest"/></application>
  </extension>
</plugin>
EOF
jar cfm "$probe/jp.updateit.coretest_1.0.0.jar" "$probe/manifest" \
    -C "$probe" plugin.xml -C "$probe" startup
startup() {
    local workspace=$1 verify_javahl=$2
    cp "$probe/jp.updateit.coretest_1.0.0.jar" plugins/
    printf 'jp.updateit.coretest,1.0.0,plugins/jp.updateit.coretest_1.0.0.jar,4,false\n' \
        >>configuration/org.eclipse.equinox.simpleconfigurator/bundles.info
    timeout 60 java -Duser.home="$scratch" -Dsubclipse.verify.javahl="$verify_javahl" \
        -jar plugins/org.eclipse.equinox.launcher_*.jar \
        -nosplash -clean -consoleLog -data "$workspace" -application jp.updateit.coretest.check
}
startup "$scratch/workspace" "$with_javahl"

if [[ -n "$dropins" ]]; then
    cd "$scratch/dropins"
    unzip -q "$dropins" -d dropins
    startup "$scratch/workspace-dropins" false
fi
