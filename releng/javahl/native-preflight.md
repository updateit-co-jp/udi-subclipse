# Windows / macOS 用 JavaHL の同梱前検査

[Issue #2](https://github.com/updateit-co-jp/udi-subclipse/issues/2) 向け。対象 OS でロードする前に、フラグメントに入れる**動的リンク構成のファイル**の取り違えを調べる。Linux でも Python 3.9 以降の標準ライブラリだけで実行できる。静的検査の `preflight_native.py` は配布物をダウンロード・展開・実行しない。末尾の実動試験は別コマンドで、ネイティブコードを実行する。

OS・CPU ごとに、署名・ハッシュと再配布条件を確認した JNI と依存ライブラリを **1 階層のディレクトリ** に用意する。別のディレクトリを指すリンクやシンボリックリンクは使わない。実行時に使う名前の実ファイルを揃える。macOS では各ファイルの `LC_ID_DYLIB` は1件だけで、自身または同一バイトの実ファイルを指す必要がある。

```bash
python3 releng/javahl/preflight_native.py win32-x86_64 /path/to/windows-x64
python3 releng/javahl/preflight_native.py macosx-aarch64 /path/to/macos-arm64
python3 releng/javahl/preflight_native.py macosx-x86_64 /path/to/macos-intel
```

- Windows: `libsvnjavahl-1.dll` と `libsvn_client-1.dll` を必須とし、他の DLL も含めて [PE32+ / x86_64 の DLL](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format) かを調べる。Windows ARM64 ネイティブ用ではない。
  - 各 DLL の通常のインポートと遅延インポート（RVA 形式）を読み取り、同じフォルダーの実ファイル名と大文字・小文字を区別せず照合する。JNI の直接の依存だけではなく、同梱したすべての DLL を調べる。参照元、通常（`missing import`）か遅延（`missing delay-load`）か、欠落した名前を最初のエラーに表示する。
  - OS 側にあると想定する名前は [`WINDOWS_SYSTEM`](preflight_native.py) と [Windows API セット](https://learn.microsoft.com/en-us/windows/win32/apiindex/windows-apisets)（`api-ms-win-` / `ext-ms-win-`）に限定する。この検査はホストの PATH を検索しない。実際の対象 OS・SDK で別のシステム DLL が必要なら、出所を確認してこの一覧を見直す。エラーを消すために OS や開発環境の DLL をそのままコピーしない。
  - 名前をコード内で組み立てて読み込む DLL、エクスポートの転送、個々の関数の有無、Windows がどのファイルを選択するかは確認しない。検査で参照が見つからないファイルも、不要とは判断できない。
- macOS: `libsvnjavahl-1.dylib` または `libsvnjavahl-1.jnilib` と `libsvn_client-1.*dylib` を必須とする。CPU 別の薄い [Mach-O](https://github.com/apple-oss-distributions/xnu/blob/main/EXTERNAL_HEADERS/mach-o/loader.h) を対象とする。システムの `/usr/lib/` と `/System/Library/` 以外の参照は、同じディレクトリ内のファイル名を `@loader_path/` で指定するか、`LC_RPATH` を `@loader_path` とした上で `@rpath/` を使う。ビルド環境の `/opt/local/` 等を参照していたら不合格。配布用に参照先を調整した場合は最終版の署名も別に検証する。
- 失敗時は原因を標準エラーに出して非ゼロ終了する。成功はヘッダー検査の範囲に限る。配下のサブディレクトリ、バージョン・署名・ライセンス、実際の読み込み元や SVN 操作は判定しない。静的リンクと Universal バイナリは対象外。

## ビルドと実機確認の区別

Apache Subversion [1.15.0 の対応表](https://subversion.apache.org/docs/release-notes/1.15.html#cmake) では CMake 単体で JavaHL はビルドできない。[JavaHL の手順](https://github.com/apache/subversion/blob/1.15.0/subversion/bindings/javahl/README) に従い Windows では Visual Studio の `__JAVAHL__` ターゲット（この版の vcproj 方式は非推奨）、macOS では Autoconf の `--enable-javahl` と `make javahl`、JUnit を設定した `make check-javahl` を使用する。

配布前に対象 OS・CPU の実 Eclipse で、外部 JavaHL なし／同版ありの両方で JNI と libsvn の実際のロード元を確認する。版の表示だけではシステム側を使っていないことは証明できない。ローカルでチェックアウト・更新・コミット、既存作業コピー形式の維持、HTTPS 認証、依存ファイル欠落時の案内を別途確認する。

検査自体の回帰テスト: `python3 -B releng/javahl/test_preflight_native.py`。実行可能なライブラリは不要。

## 対象 OS での実動試験（出荷判定前）

静的検査と異なり、**指定したファイルを実際にロードする**。OS 側の依存も含めて出所、署名、ハッシュを確認した候補だけを、対象 OS の使い捨て検証環境で試す。開発者の日常環境や実際の作業コピーを指定しない。対象 CPU の HotSpot JDK 21 を `JAVA_HOME` に設定する。`svn-javahl.jar` には `Bundle-Version` が必要。JNI と動的 libsvn は上の静的検査を通過する 1 階層のフォルダーに置く。

Windows x86_64（PowerShell）:

```powershell
python -B releng/javahl/smoke_platform.py win32-x86_64 1.15.0 "C:\work\svn-javahl.jar" "C:\work\native"
```

macOS（Apple Silicon の例。Intel 用は `macosx-x86_64` と該当するファイルを指定）:

```bash
python3 -B releng/javahl/smoke_platform.py macosx-aarch64 1.15.0 /path/to/svn-javahl.jar /path/to/native
```

- Linux x86_64 は既存の [smoke-linux.sh の手順](README.md)を使う。これまでどおり `/proc/self/maps` で照合する。
- Windows・macOS は静的検査後に隔離した一時ディレクトリで JVM を起動し、JavaHL の初期化前に JVM の OS・CPU を検査する。macOS の JNI は `.jnilib` か `.dylib` のどちらか一方だけを置く。Windows の検索パスは候補フォルダーと OS のディレクトリに限定し、macOS は `DYLD_*` を引き継がない。
- API の JAR・版、JNI / libsvn の版とロード元を照合する。ローカル FSFS へのインポート、2 作業コピーのチェックアウト、ステータス・差分、コミット・更新、両作業コピーの形式 31 を確認し、最後にロード元を再照合する。終了コード 0 と `PASS` の両方を確認する。
- HotSpot の [VM.dynlibs](https://github.com/openjdk/jdk21u/blob/master/src/hotspot/share/services/diagnosticCommand.hpp) を同一 JVM 内で利用する。[Windows の出力](https://github.com/openjdk/jdk21u/blob/master/src/hotspot/os/windows/os_windows.cpp)はモジュール数とパス長に上限があるため、128 件以上、259 文字以上、明らかな文字化けは判定不能として不合格にする。短い ASCII の検証用パスを推奨する。[macOS の出力](https://github.com/openjdk/jdk21u/blob/master/src/hotspot/os/bsd/os_bsd.cpp)も含め、未対応の形式や取得不能を成功とみなさない。JNI と動的 libsvn 以外の依存先、個々の OS 設定への影響、実 Eclipse での起動、HTTPS 接続、署名・再配布可否の判定には使えない。

### 検査コードだけをテストする

`python3 -B releng/javahl/test_smoke_platform.py` は実 JVM の代わりにモックを使う。次は JDK 21 と JavaHL API JAR がある場合に実行できる合成テストの例。空の一時ディレクトリを使い、JNI は実行しない。

```bash
out=$(mktemp -d)
mkdir "$out/cases"
javac -cp "$api" -d "$out" releng/javahl/JavaHLSmoke.java releng/javahl/JavaHLSmokeTest.java
java -cp "$out:$api" JavaHLSmokeTest "$out/cases"
```

ここで `api` は API JAR のパス。上の例は Linux / macOS 用。Windows のクラスパス区切りは `;` を使用する。テスト後の一時ディレクトリは不要。
