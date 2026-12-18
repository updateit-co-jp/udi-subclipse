# Windows x86_64 版 JavaHL の同梱候補

[Issue #2](https://github.com/updateit-co-jp/udi-subclipse/issues/2) 向けの **開発・検証用** 構成です。Windows 用の配布が完成したわけではありません。標準ビルド・自動リリースからは呼びません。

## 必要なもの

- JDK 21、Python 3.9 以上、[Windows の事前検査 #57](https://github.com/updateit-co-jp/udi-subclipse/pull/57)（[遅延依存チェック追加後](https://github.com/updateit-co-jp/udi-subclipse/commit/e7001a834db02574f1e6483f98b0133c13ca8d66)）。他のプラットフォームをステージしていないクリーンな作業ツリーを使います。
- Apache Subversion 1.15.0 の JavaHL API JAR と、検証済みの x86_64 DLL を置いたディレクトリ。直下に `libsvnjavahl-1.dll`、`libsvn_client-1.dll`、依存する DLL と次の3ファイルを用意してください。配布元・ビルド入力・ハッシュ・署名・再配布条件は、あらかじめ個別に確認します。
- Windows の System32 が提供する ODBC・LDAP と、外部の Microsoft Visual C++ 再頒布可能パッケージ (x64) の DLL は梱包対象から除外します。実際に導入する Windows には再頒布可能パッケージが必要です。
  - `LICENSE`：同梱物のライセンス原文。
  - `NOTICE`：必要な帰属、変更、通知。
  - `PROVENANCE.md`：出所、版、元のハッシュ、ビルド手順、変更内容、署名、依存先、検証対象・結果。
- Eclipse 4.36 以上（Windows x86_64）。Eclipse 側の [JNA](https://github.com/java-native-access/jna/blob/5.17.0/LICENSE) 5.17 以上 6 未満を Windows 用の機能で参照します。JNA のコードやバイナリをこの更新サイトへ再収録しません。アダプターの原文と表示は [#54](https://github.com/updateit-co-jp/udi-subclipse/pull/54) も取り込んで確認してください。

## 候補を作る

以下はリポジトリのルートから Bash で実行する例です。PowerShell では `./mvnw` を `.\mvnw.cmd` に、`python3` を使用する Python 3 のコマンドに読み替えます。

```bash
python3 -B releng/javahl/test_stage_windows.py
python3 -B releng/javahl/stage_windows.py /path/to/svn-javahl.jar /path/to/windows-x86_64
./mvnw -B -ntp -Pjavahl-windows clean verify
python3 -B releng/verify-site.py
python3 -B releng/javahl/verify_windows_site.py
```

出力は `releng/javahl-windows-site/target/*.zip`。標準配布と別です。ステージ時に実ファイル、CPU、通常・遅延インポート、API の版、通知文書の有無を確認します。生成後は p2 の選択条件、依存、各 JAR の内容とステージした実データ、SHA-256 を照合します。これらは署名や再配布条件の検証にはなりません。

- DLL 以外のバイナリ、シンボリックリンク、予約デバイス名、Windows のシステム用 DLL をステージしないでください。
- **別の同梱 DLL を遅延読み込みする構成は対象外**です。検索先の制限は初回の読み込みだけに適用され、後の読み込みに引き継がれないためです。該当する場合は、対象依存を通常リンクした候補を別途用意します。対象外の DLL を消すだけでは解決しません。
- 検査では、コード内で動的に組み立てる名前やエクスポート転送まで確認できません。実行時の依存、署名、ライセンスも含めて確認できるまでは公開しません。

## 起動時の確認と対象機での試験

Eclipse への導入後は、インストール詳細の「プラグイン」で
`jp.updateit.subclipse.javahl.win32.x86_64` を選び、プラグイン情報から
`LICENSE`、`NOTICE`、`PROVENANCE.md`、`SHA256SUMS` をオフラインで開けることも確認します。
候補 ZIP の検査はフラグメントの展開指定と相対リンクを確認しますが、実機での表示確認は別途必要です。

同梱 JNI の絶対パスを使い、[初回の依存解決](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-loadlibraryexw)の検索ディレクトリを DLL のあるフォルダーと System32 に限定します。Eclipse 全体の PATH や作業ディレクトリ、DLL 検索設定は変更しません。読み込み済み DLL の再利用は別問題であり、全依存の由来を保証する仕組みではありません。JNI と libsvn は [実行中の Eclipse 自身のモジュール一覧](https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-enumprocessmodules)と [Unicode ファイル名](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulefilenamew)から照合し、版・実ロード元を確認できない場合は使用不可とします。

Java 側の動作だけを確認するには、`JNA` に Eclipse の `plugins/com.sun.jna_5.17.../`（または JAR）を指定し、次のテストを使います。候補 DLL を実行しないテストです。

```bash
mkdir -p target/windows-test
javac -cp "$JNA" -d target/windows-test \
  bundles/svnapi.javahl/src/org/tigris/subversion/clientadapter/javahl/WindowsNativeLibraries.java \
  releng/javahl/WindowsNativeLibrariesTest.java
java -cp "$JNA:target/windows-test" org.tigris.subversion.clientadapter.javahl.WindowsNativeLibrariesTest
```

Windows のクラスパス区切りは `:` ではなく `;` です。

1. 署名等の確認後、[単体スモーク試験 #62](https://github.com/updateit-co-jp/udi-subclipse/pull/62) と、実際の Eclipse への新規導入・更新を実施します。単体試験の PATH は子プロセス内だけの設定です。Eclipse 側で PATH を加えることは前提にしません。
2. 既存の JavaHL なし・同版あり、非 ASCII パス、依存不足、他プラグインとの共存をそれぞれ確認します。
3. Eclipse の SVN ビューからチェックアウト、差分、コミット、別の作業コピーへの更新、HTTPS の認証と証明書確認を実施します。Linux 上のビルドやテスト用ヘッダーによる検査はこれらの代わりにはなりません。


## Windows CI と正式配布の区別

- Windows x86_64 の候補CIでは、固定した JavaHL 入力をステージし、実 JNI とライブラリの版・ロード元、FSFS の操作、標準／Windows p2 ZIP、Eclipse 4.36 の新規導入と旧 dev1 からの更新を同じジョブで検証します。候補ZIPをActions成果物として公開しません。
- 現在の入力は、上流の[差し替え後の `v1.15.0`](https://github.com/updateit-co-jp/udi-javahl/releases/tag/v1.15.0)（[コミット `9d02ea9f`](https://github.com/updateit-co-jp/udi-javahl/commit/9d02ea9f370ef42b5443c07e8d7d152345c43d71)）の `javahl-1.15.0-windows-x86_64.zip` です。Windows 用の SHA-256 は [`javahl-release.properties`](javahl-release.properties) の `sha256.windows-x86_64` が正本です。API JAR には上流で OSGi の識別子・版が入っており、候補 CI は ZIP と内包 JAR・DLL のハッシュを照合し、JAR と DLL を書き換えずにステージします。
- 差し替え前の ZIP は同じタグ・ファイル名でもハッシュが異なり、現在の固定値では受け付けません。マニフェストの3項目を補う処理は当時の入力だけを対象にした候補検証用です。現行 ZIP には適用せず、正式配布モードでは旧 ZIP 自体を拒否します。将来 Windows だけ別のタグを使用する場合は `tag.windows-x86_64` で指定できます。共通タグの差し替え時は他 OS のハッシュも照合してください。
- **上流 ZIP の差し替えや候補 CI 合格は、Subclipse の Windows 版の正式配布承認ではありません。** 出所、第三者 DLL の再配布条件、署名または署名方針を確認し、承認記録をこのリポジトリの Issue に残します。[`windows-distribution.properties`](windows-distribution.properties) には対象 ZIP と同じ `approved.sha256` とその Issue コメント URL（`approval.record`）が必要です。両欄が空の状態では正式モードは通りません。リポジトリ変数 `SUBCLIPSE_WINDOWS_RELEASE=true` だけでは承認の代わりになりません。
- 有効化後のタグまたは既存タグの再実行で、Windows試験が失敗するとリリースに添付しません。成功時は subclipse-javahl-windows-x86_64-<Subclipseタグ>.zip を標準版やLinux版と別の資材としてドラフトに添付します。
