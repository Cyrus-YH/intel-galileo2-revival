#!/usr/bin/env bash
# Cross-build a user-local CPython for the specific Galileo IoT DevKit 3.5 sysroot.
set -euo pipefail
umask 077

if [[ $# -ne 3 ]]; then
    echo "Usage: $0 IMAGE.img Python-3.12.16.tar.xz openssl-3.5.10.tar.gz" >&2
    exit 2
fi
image=$(realpath "$1")
python_src=$(realpath "$2")
ssl_src=$(realpath "$3")
jobs=${JOBS:-4}
output=${GALILEO_OUT:-"$PWD/.local/python"}
case "$jobs" in ''|*[!0-9]*|0) echo 'JOBS must be a positive integer' >&2; exit 2 ;; esac
if [[ $(uname -m) != x86_64 ]]; then
    echo 'Use an x86_64 Linux build host.' >&2
    exit 2
fi
for tool in gcc make ar strip readelf nm perl tar debugfs sha256sum; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 2; }
done
check_input() {
    local path=$1 expected=$2 actual
    [[ -f $path ]] || { echo "Expected a regular file: $path" >&2; exit 2; }
    actual=$(sha256sum < "$path")
    [[ ${actual%% *} == "$expected" ]] || { echo "Checksum mismatch: $path" >&2; exit 2; }
}
check_input "$image" 333aa6d205be2f80736e02eff3525b6bf8fa65b354983e4175be46524eebde15
check_input "$python_src" b5796915dc45ff745cfb4e990a7e7c93d6f546328a102ce31448d69ebc37575c
check_input "$ssl_src" 809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03
if [[ -n ${CA_BUNDLE:-} ]]; then
    CA_BUNDLE=$(realpath "$CA_BUNDLE")
    [[ -s $CA_BUNDLE ]] || { echo 'CA_BUNDLE is empty or missing.' >&2; exit 2; }
fi

mkdir -p "$output"
output=$(realpath "$output")
name=Python-3.12.16-Galileo-i586.tar.gz
for candidate in "$output/$name" "$output/$name.sha256" "$output/$name.partial"; do
    if [[ -e $candidate || -L $candidate ]]; then
        echo "Refusing to overwrite $candidate" >&2
        exit 2
    fi
done
root=$(mktemp -d "${TMPDIR:-/tmp}/galileo-python.XXXXXXXX")
if [[ $root =~ [[:space:]] || $root != /* ]]; then
    echo 'Use an absolute Linux TMPDIR without spaces.' >&2
    exit 2
fi
echo "Build tree and logs: $root"
trap 'echo "Build failed at line $LINENO. Inspect the logs in $root." >&2' ERR
cd "$root"
mkdir -p sys/usr native target ssl/lib
tar xf "$python_src"
tar xf "$ssl_src"

echo '1/5 Extracting libraries and headers from the reference root partition'
dd if="$image" of=root.ext3 bs=1M skip=52 count=1683 status=none
{
    debugfs -R 'rdump /lib sys' root.ext3
    debugfs -R 'rdump /usr/include sys/usr' root.ext3
    debugfs -R 'rdump /usr/lib sys/usr' root.ext3
} >sysroot.log 2>&1
test -f sys/lib/libc.so.6
test -f sys/usr/include/stdio.h
test -f sys/usr/lib/i586-poky-linux/4.9.1/libgcc.a

# The Quark target has no SSE or MMX. Keep the device's libc and startup files.
cat >cc586 <<'EOF'
#!/bin/sh
s=$(dirname "$0")/sys
exec gcc -m32 -march=i586 -mtune=i586 -mno-sse -mno-mmx -mfpmath=387 \
    --sysroot="$s" -B"$s/usr/lib/i586-poky-linux/4.9.1/" -B"$s/usr/lib/" \
    -L"$s/usr/lib/i586-poky-linux/4.9.1" -L"$s/usr/lib" -L"$s/lib" \
    -Wl,-rpath-link,"$s/lib:$s/usr/lib" "$@"
EOF
chmod +x cc586
cat >compat.c <<'EOF'
typedef long long ll;
extern ll __divdi3(ll, ll);
extern ll __moddi3(ll, ll);
ll __divmoddi4(ll a, ll b, ll *rem) {
    *rem = __moddi3(a, b);
    return __divdi3(a, b);
}
EOF
"$root/cc586" -fPIC -O1 -c compat.c -o divmod.o
ar rcs sys/usr/lib/i586-poky-linux/4.9.1/libgcc.a divmod.o

echo '2/5 Building the native interpreter for CPython build tools'
cd "$root/native"
../Python-3.12.16/configure --with-ensurepip=no CFLAGS="-O1 -g0" >../native.log 2>&1
make -j"$jobs" >>../native.log 2>&1
./python -V

echo '3/5 Building static OpenSSL libraries for i586'
cd "$root/openssl-3.5.10"
CC="$root/cc586" ./Configure linux-x86 no-asm no-shared no-tests no-module \
    no-engine no-apps no-docs --prefix="$root/ssl" --openssldir=/etc/ssl \
    -Os -fPIC >../openssl.log 2>&1
make -j"$jobs" build_libs >>../openssl.log 2>&1
cp -a include "$root/ssl/"
cp libcrypto.a libssl.a "$root/ssl/lib/"

echo '4/5 Cross-compiling CPython and staging the user installation'
cd "$root/target"
export CC="$root/cc586" CFLAGS="-Os -g0 -fno-strict-aliasing" PKG_CONFIG=/bin/false
export CPPFLAGS="-I$root/sys/usr/lib/libffi-3.1/include"
export LIBFFI_CFLAGS="$CPPFLAGS" LIBFFI_LIBS="-lffi"
export ac_cv_file__dev_ptmx=yes ac_cv_file__dev_ptc=no ac_cv_buggy_getaddrinfo=no
export ac_cv_have_long_long_format=yes
../Python-3.12.16/configure --prefix=/home/xuser/py312 \
    --build=x86_64-pc-linux-gnu --host=i586-poky-linux-gnu \
    --with-build-python="$root/native/python" --disable-test-modules \
    --with-ensurepip=no --with-openssl="$root/ssl" --with-openssl-rpath=no \
    >../target.log 2>&1
make -j"$jobs" >>../target.log 2>&1
make -j"$jobs" altinstall DESTDIR="$root/stage" >../install.log 2>&1

echo '5/5 Checking target modules and packaging py312'
cd "$root"
stage="$root/stage/home/xuser/py312"
modules="$stage/lib/python3.12/lib-dynload"
ln -s python3.12 "$stage/bin/python3"
# Explicitly link both extension modules against the new local static archives.
for mod in _ssl _hashlib; do
    src=_ssl
    if [[ $mod == _hashlib ]]; then src=_hashopenssl; fi
    so="$modules/$mod.cpython-312-i386-linux-gnu.so"
    "$root/cc586" -shared -fPIC -Os -DPy_BUILD_CORE_MODULE -Issl/include -Itarget \
        -IPython-3.12.16/Include -IPython-3.12.16/Include/internal \
        -IPython-3.12.16/Modules "Python-3.12.16/Modules/$src.c" \
        -Wl,--exclude-libs,ALL ssl/lib/libssl.a ssl/lib/libcrypto.a -ldl -lpthread -o "$so"
    nm -D "$so" | grep "PyInit_$mod"
    readelf -d "$so" | grep NEEDED
done
cp openssl-3.5.10/LICENSE.txt "$modules/OPENSSL-LICENSE.txt"
cp Python-3.12.16/LICENSE "$stage/lib/python3.12/LICENSE.txt"
strip "$stage/bin/python3.12" "$modules"/*.so
readelf -h "$stage/bin/python3.12" | grep 'ELF32'
if [[ -n ${CA_BUNDLE:-} ]]; then
    cp "$CA_BUNDLE" "$stage/cacert.pem"
    mkdir -p "$stage/lib/python3.12/site-packages"
    cat >"$stage/lib/python3.12/site-packages/sitecustomize.py" <<'EOF'
import os
import sys
os.environ.setdefault("SSL_CERT_FILE", os.path.join(sys.prefix, "cacert.pem"))
EOF
else
    echo 'No custom CA bundle supplied. Check the board trust store before using TLS.'
fi
tar czf "$output/$name.partial" --exclude='*.a' --exclude='*.pyc' \
    --exclude='py312/include' --exclude='py312/lib/python3.12/config-*' \
    -C "$root/stage/home/xuser" py312
gzip -t "$output/$name.partial"
cd "$output"
ln "$name.partial" "$name"
unlink "$name.partial"
set -o noclobber
sha256sum "$name" >"$name.sha256"
sha256sum -c "$name.sha256"
echo "Created $output/$name"
