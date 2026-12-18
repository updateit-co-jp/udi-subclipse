#!/usr/bin/env bash
# Stage binaries for the optional Linux x86_64 update site.
set -euo pipefail
# Do not run native code for an old copy-only invocation.
if [[ $# != 7 || $1 != --run-smoke || $(uname -s) != Linux || $(uname -m) != x86_64 ]]; then
    echo "Usage (Linux x86_64): bash $0 --run-smoke API.jar LIBSVN_DIR JNI.so LICENSE NOTICE PROVENANCE.md" >&2
    echo "Only use binaries whose source, signature and checksums you have verified." >&2
    exit 2
fi
shift
version=1.15.0
api=$(realpath -e -- "$1")
libs=$(realpath -e -- "$2")
jni=$(realpath -e -- "$3")
license=$(realpath -e -- "$4")
notice=$(realpath -e -- "$5")
provenance=$(realpath -e -- "$6")
cd "$(dirname -- "$0")/../.."
host=bundles/svnapi.javahl/lib
fragment=bundles/svnapi.javahl.linux.x86_64/native
for input in "$api" "$jni" "$license" "$notice" "$provenance"; do
    [[ -f "$input" && -s "$input" ]] || { echo "Missing input: $input" >&2; exit 2; }
done
[[ ! -e "$host" && ! -L "$host" && ! -e "$fragment" && ! -L "$fragment" ]] || {
    echo "Staging is already present. Use a clean checkout/worktree for new inputs." >&2
    exit 2
}

fail() { echo "$*" >&2; exit 2; }

for target in "$host" "$fragment"; do
    grep -Fxq "Bundle-Version: $version.qualifier" "$(dirname "$target")/META-INF/MANIFEST.MF" ||
        fail "The candidate and bundle versions must agree: $target"
done

# Keep both moves on the same filesystem. Do not bundle unrelated host dependencies.
scratch=$(mktemp -d "$PWD/bundles/.stage-linux.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
mkdir "$scratch/native" "$scratch/lib"
cp -- "$api" "$scratch/lib/svn-javahl.jar"
# Reuse the adapter already distributed by this repository; do not take this from the JNI packages.
cp -- bundles/svnapi.javahl/vendor/adapter-javahl-1.9.4.jar "$scratch/lib/adapter-javahl.jar"
cp -- "$jni" "$scratch/native/libsvnjavahl-1.so"
shopt -s nullglob
svn_libraries=("$libs"/libsvn_*-1.so.[0-9])
(( ${#svn_libraries[@]} )) || fail "No libsvn shared libraries in $libs"
for path in "${svn_libraries[@]}"; do
    name=${path##*/}
    [[ -f "$path" && $name =~ ^libsvn_[a-zA-Z0-9_]+-1[.]so[.][0-9]$ ]] ||
        fail "Unexpected libsvn input: $path"
    cp -- "$path" "$scratch/native/$name"
done
cp -- "$license" "$scratch/native/LICENSE"
cp -- "$notice" "$scratch/native/NOTICE"
cp -- "$provenance" "$scratch/native/PROVENANCE.md"
if ! grep -Eq "(^|[^0-9.])${version//./[.]}([^0-9.]|[.]([^0-9]|$)|$)" "$scratch/native/PROVENANCE.md" ||
    ! grep -Eq '(^|[^[:xdigit:]])([[:xdigit:]]{64}|[[:xdigit:]]{128})([^[:xdigit:]]|$)' "$scratch/native/PROVENANCE.md"; then
    fail "PROVENANCE.md must identify the $version inputs and upstream SHA-256 or SHA-512."
fi

# Inspect every copy, including optional modules not exercised by a local checkout.
for path in "$scratch/native/"*.so*; do
    header=$(od -An -tx1 -N20 -- "$path" | tr -d '[:space:]')
    # ELF64, little endian, ET_DYN, EM_X86_64.
    [[ ${header:0:14} == 7f454c46020101 && ${header:32:8} == 03003e00 ]] ||
        fail "Expected a Linux x86_64 shared object: $path"
    name=${path##*/}
    if [[ $name == libsvn_* ]]; then
        [[ $(patchelf --print-soname "$path") == "$name" ]] || fail "SONAME mismatch: $name"
    fi
    needed=$(patchelf --print-needed "$path")
    while IFS= read -r dep; do
        case "${dep##*/}" in
            libsvn_*) [[ $dep != */* && -f "$scratch/native/$dep" ]] ||
                fail "Unbundled libsvn dependency: $name -> $dep" ;;
        esac
    done <<< "$needed"
done

# Smoke the selected build before changing its RPATH. Its source directory may supply
# OS prerequisites (APR, Serf, ...); keep those out of the fragment.
bash releng/javahl/smoke-linux.sh "$version" "$scratch/lib/svn-javahl.jar" "$jni" "$libs"
cmp -- "$jni" "$scratch/native/libsvnjavahl-1.so"
for path in "$scratch/native/"libsvn_*-1.so.[0-9]; do
    cmp -- "$libs/${path##*/}" "$path"
done

record_hashes() {
    (cd "$scratch" && export LC_ALL=C && sha256sum lib/*.jar native/*) > "$scratch/hashes"
    mv -- "$scratch/hashes" "$scratch/native/$1"
}
record_hashes INPUT-SHA256SUMS
for path in "$scratch/native/"*.so*; do
    # Use $ORIGIN before the process's search path, including for indirect libsvn dependencies.
    # The runtime wrapper still verifies every actual SVN library mapping.
    patchelf --force-rpath --set-rpath '$ORIGIN' "$path"
    [[ $(patchelf --print-rpath "$path") == '$ORIGIN' ]] || fail "RPATH not set: $path"
done
record_hashes SHA256SUMS
mv -nT -- "$scratch/native" "$fragment"
[[ ! -d "$scratch/native" ]] || fail "Staging appeared during validation: $fragment"
if ! mv -nT -- "$scratch/lib" "$host" || [[ -d "$scratch/lib" ]]; then
    mv -T -- "$fragment" "$scratch/native"
    fail "Unable to stage host: $host"
fi
