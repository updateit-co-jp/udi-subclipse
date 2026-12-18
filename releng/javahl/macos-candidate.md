# macOS 版 JavaHL の同梱候補を検証する

[Issue #2](https://github.com/updateit-co-jp/udi-subclipse/issues/2) の開発用構成。**配布可能な macOS ビルドが完成したという意味ではありません。** 標準ビルドとリリース用ワークフローからはこのプロファイルを呼びません。

## 前提

- [#48](https://github.com/updateit-co-jp/udi-subclipse/pull/48) の JavaHL ホストと、[#37](https://github.com/updateit-co-jp/udi-subclipse/pull/37) の [事前検査](https://github.com/updateit-co-jp/udi-subclipse/blob/08f0374f69265b5e78a1646a33ac661b22aa2176/releng/javahl/native-preflight.md) が揃った作業ツリーを使います。単独で #37 のファイルがない場合はステージを開始しません。既存の Linux ステージとは別のクリーンな作業ツリーにしてください。
- JDK 21、Python 3.9 以上、Subversion **1.15.0** の JavaHL API JAR 1点、Apple Silicon と Intel の両方の入力が必要です。ネイティブバイナリ、署名、再配布の許諾をこのリポジトリから取得することはできません。
- 各 CPU のディレクトリ直下に署名・出所を確認した `libsvnjavahl-1.dylib`、`libsvn_client-1.*dylib`、依存する全 dylib と、下記の3文書を実ファイルで揃えます。`.jnilib` のみ、Universal、シンボリックリンク、固定の開発環境パス、異なる CPU が混在する構成は対象外です。バイナリの名前や参照を変えた場合は変更後の署名が必要です。
  - `LICENSE`：各同梱物の再配布に必要なライセンス原文。
  - `NOTICE`：帰属、変更点、上流の通知など同梱に必要な表記。
  - `PROVENANCE.md`：出所、版、元のハッシュ、ビルド手順・依存先、変更・署名、検証対象の OS / CPU と結果。
- 同梱の是非は文書が存在するだけでは判定できません。ホスト側のアダプターの表示・原文は [#54](https://github.com/updateit-co-jp/udi-subclipse/pull/54) も取り込んで確認します。

## 検証用サイトの作成

リポジトリのルートで、事前に検証した入力のみを指定します。

```bash
python3 -B releng/javahl/test_stage_macos.py
python3 -B releng/javahl/stage_macos.py \
  /path/to/svn-javahl.jar /path/to/aarch64 /path/to/x86_64
./mvnw -B -ntp -Pjavahl-macos clean verify
python3 -B releng/verify-site.py
python3 -B releng/javahl/verify_macos_site.py
```

ステージではマニフェスト、Mach-O、依存名を確認します。元ファイルは書き換えず、両 CPU の検査が通ってから専用ディレクトリへ配置します。成果物は `releng/javahl-macos-site/target/*.zip`。標準の `releng/update-site` とは別です。検証スクリプトは p2 のインストール条件、各フラグメントとホスト JAR に入ったバイト列、SHA-256 一覧を照合します。ハッシュは梱包中の差分を確認するもので、配布元の真正性や署名を保証しません。

JVM の出力解析のみを、ネイティブバイナリを使わずに検査する場合は以下を実行します。この検査は実ロード元の確認に代わりません。

```bash
mkdir -p target/macos-parser
javac -d target/macos-parser \
  bundles/svnapi.javahl/src/org/tigris/subversion/clientadapter/javahl/MacLibraryPaths.java \
  releng/javahl/MacLibraryPathsTest.java
java -cp target/macos-parser org.tigris.subversion.clientadapter.javahl.MacLibraryPathsTest
```

### 固定した公式 ZIP を使う場合

両 CPU の ZIP を同じ版のリリースから取得し、リポジトリの SHA-256 と照合してから展開します。
公式 ZIP は文書をルート、共有ライブラリを `native/` に置くため、上の手動入力とレイアウトが異なります。
検証済みのアーカイブを専用の作業ツリーに取り込むには次を実行します。

```bash
bash releng/javahl/fetch-javahl.sh macos-aarch64 macos-x86_64 --out /path/to/verified-inputs
python3 -B releng/javahl/prepare_macos_release.py \
  /path/to/verified-inputs/macos-aarch64 /path/to/verified-inputs/macos-x86_64
```

API JAR とすべての dylib を各 ZIP の `SHA256SUMS` と再照合し、両 CPU の API JAR は実際のエントリ内容が一致する場合に限り共有します（ZIP 内の時刻の差は許容）。
その後は同じ `-Pjavahl-macos` でビルドします。この手順は署名・配布の承認や実機での動作確認を代行しません。

## 実機で別途必要な確認

Eclipse への導入後は、インストール詳細の「プラグイン」で
`jp.updateit.subclipse.javahl.macosx.aarch64` または `jp.updateit.subclipse.javahl.macosx.x86_64` を選び、プラグイン情報から
`LICENSE`、`NOTICE`、`PROVENANCE.md`、`SHA256SUMS` をオフラインで開けることも確認します。
候補 ZIP の検査はフラグメントの展開指定と相対リンクを確認しますが、実機での表示確認は別途必要です。

1. [#62](https://github.com/updateit-co-jp/udi-subclipse/pull/62) のスモーク試験で対象機の JavaHL を確認し、その後に実際の Eclipse 4.36 以上へ導入します。Apple Silicon 版と Intel 版の双方で実施してください。ネイティブコードの署名要件、対応 OS 版、外部の JavaHL なし／同版ありをそれぞれ確認します。
2. macOS Cocoa の JVM アーキテクチャに対応するフラグメント1つとホストだけが選ばれることを確認します。起動時は同一 JVM の [HotSpot のライブラリ一覧](https://github.com/openjdk/jdk21u/blob/master/src/hotspot/os/bsd/os_bsd.cpp) を `VM.dynlibs` で取得し、JNI・libsvn の実ロード元と版を照合します。非対応 JVM、一覧形式が不明な場合や別の libsvn が既にロードされている場合は使用不可です。
3. Eclipse の SVN ビューから使い捨てリポジトリのチェックアウト、差分、コミット、別の作業コピーへの更新を確認します。既存環境からの更新、HTTPS 認証、証明書の扱い、依存不足時の案内を別途確認してください。テスト用ヘッダーでの p2 検査や Linux 上での試験は、これらに代わりません。
