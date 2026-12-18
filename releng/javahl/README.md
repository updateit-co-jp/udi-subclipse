# JavaHL 同梱候補の事前検査（Linux x86_64）

他の OS の開発用サイトは [macOS 版](macos-candidate.md) と [Windows x86_64 版](windows-candidate.md) の手順を参照してください。

Eclipse に組み込む前に、出荷候補の JavaHL API JAR、JNI、本体 libsvn の組み合わせを検証する。JDK 21、Bash、coreutils と `/proc` が必要。旧版の切り分けにも同じ手順を使える。

署名とハッシュを検証した成果物を隔離したディレクトリに展開し、リポジトリのルートから以下を実行する。ネイティブコードをロードするため、出所を確認したファイルだけを指定すること。

```bash
export JAVA_HOME=/path/to/jdk-21
bash releng/javahl/smoke-linux.sh 1.15.0 \
  /path/to/java/svn-javahl.jar \
  /path/to/native/libsvnjavahl-1.so \
  /path/to/native/libsvn-directory
```

任意の HTTPS 試験では、上のコマンドの末尾に `--https` を付ける。通常の 4 引数だけならサーバーは起動しない。

- 追加要件は非 root ユーザー、Python 3、OpenSSL、curl、Apache HTTP Server 2.4（event MPM、SSL、Basic 認証、DAV、`mod_dav_svn`）。Debian 系の `/usr/sbin/apache2` と `/usr/lib/apache2/modules` を既定とし、別の場所では `JAVAHL_TEST_HTTPD` と `JAVAHL_TEST_MODULES` で実行ファイルとモジュールディレクトリを指定する。
- 一時ディレクトリにテスト用 CA、サーバー証明書、認証情報、FSFS リポジトリーを作成。接続先はループバックだけに制限する。証明書検証を有効にしたまま、匿名では認証を要求されること、認証した JavaHL の書き込みと更新が TLS 経由であることを確認する。終了時にテストサーバーを停止し、一時ディレクトリを削除する。
- HTTPS の合格条件はコマンドの終了コード 0 と最終行の `PASS: authenticated JavaHL DAV write and update over loopback HTTPS`。外部サービス、プロキシ、認証 UI の試験は別途必要。

両方式の共通項目：

- JAR の `Bundle-Version`、JNI のビルド版、実際に読み込まれた libsvn の版が指定版と一致することを確認する。
- JavaHL JNI は指定ファイルそのものを、動的 libsvn は指定ディレクトリ内を使ったことをプロセスのメモリマップで確認する。同じ版でも、別の場所の libsvn を読み込んだ場合は不合格。APR、glibc 等の依存は環境にあるものも利用できる。静的リンク構成はこの検査の対象外。
- 一時的なローカル FSFS リポジトリを使い、初期コミット、2作業コピーのチェックアウト、変更状態の取得、差分、コミット、もう一方の作業コピーの更新が通ることを確認する。新規作業コピーの形式が31であることも検査する。
- 全条件を満たすと `PASS` を表示して終了する。版違い・依存不足・取り違え等は終了ステータスが非ゼロになる。既存リポジトリや既存設定は変更せず、アーカイブの取得やファイルのインストールもしない。

この検査は Eclipse/p2 への組み込み、OS別の再配布可否、HTTPS 認証、他の Linux ディストリビューションでの動作を保証しない。次は Linux 用の OSGi バンドルと p2 更新サイトに組み込み、クリーンな Eclipse の Team 操作で JavaHL が選択されること、実際のロード元、既存作業コピーの読み書きを確認する。

## Linux x86_64 の p2 導入候補を組み立てる

手元で用意した JavaHL を使って、専用の更新サイトを組み立てる手順です。JDK 21、Eclipse Platform 4.36 (2025-06) 以降、Linux GTK x86_64 が対象。JavaHL 1.15.0 の API JAR・JNI と同じビルドの動的 libsvn、対応する LICENSE／NOTICE、入手元・バージョン・検証したハッシュを記録したファイルを用意します。同梱する候補の来歴・再配布条件は公開前に配布者が確認してください。

既存環境を変更しないように、sudo を使わず別 worktree で作業します。上記のスモークに必要な環境に加え、GNU coreutils、grep、cmp、patchelf を使います。

**このコマンドは指定したネイティブコードを実行します。** 配布元の署名とハッシュを確認した入力だけを、検証中に変更されない場所に置いてください。旧来の 6 引数だけの呼び出しは、意図せず実行しないように停止します。

    bash releng/javahl/stage-linux.sh --run-smoke \
      /path/to/svn-javahl.jar /path/to/libsvn-dir /path/to/libsvnjavahl-1.so \
      /path/to/LICENSE /path/to/NOTICE /path/to/PROVENANCE.md
    ./mvnw -B -ntp -Pjavahl-linux clean verify

ステージングでは、各 ELF のアーキテクチャ、libsvn の SONAME と直接の依存関係を調べ、選んだ API・JNI・libsvn で上記のローカルスモークを実施します。版やロード元が合わない場合や、必要な libsvn が不足している場合はビルド用の配置を行いません。

- PROVENANCE.md には出典、対象バージョン、確認した配布元の SHA-256 を記録します。スクリプトは版とハッシュの記載を確認しますが、署名の検証や配布元との照合を代行しません。
- フラグメントの native/INPUT-SHA256SUMS に RPATH 設定前、native/SHA256SUMS に設定後のハッシュを記録します。対象はホストの JAR、JNI、libsvn、権利表示、出典です。後者には前者自身のハッシュも含みます。個別に読み込まれない任意モジュールの版までスモークで判断できるわけではないため、すべて同じビルドから選んでください。

ステージングの分岐だけを確認するには、Linux x86_64 で `python3 releng/javahl/test_stage_linux.py` を実行します。これはダミーの入力と処理を使うため、ネイティブコードの検証にはなりません。

### 同梱文書を確認する

ビルド後の Linux 用 ZIP に、フラグメントの About と参照先が収録されているかを検査します。

```bash
python3 releng/javahl/verify_linux_notices.py releng/javahl-site/target/*.zip
```

p2 で導入した後は、Eclipse の［インストール詳細］→［プラグイン］で
`jp.updateit.subclipse.javahl.linux.x86_64` を選び、プラグインの情報を開きます。
このフラグメントは展開型です。About から、`native/` の LICENSE、NOTICE、
来歴、加工前後のハッシュ一覧そのものを参照できます。別の写しは作りません。

この検査で確認するのは展開設定、同梱文書へのリンク、原文と加工後のハッシュ一覧の一致です。
来歴の真偽、署名、OS の依存関係や再配布の可否を検証するものではありません。

### 導入と動作確認

生成する候補は releng/javahl-site/target/*.zip です。Eclipse の「新規ソフトウェアのインストール」でアーカイブとして追加し、「udi-subclipse JavaHL (Linux x86_64)」を選びます。専用の native fragment は Linux x86_64 に限定され、JavaHL feature は本体 feature をあわせて導入します。既存の別の JavaHL adapter と同時に入れる運用は対象外です。警告が出た場合は、別の JavaHL plugin や eclipse.ini の subversion.native.library 指定を確認して Eclipse を再起動します。

- JNI と共有 libsvn はフラグメント内から読み込み、版とロード元のどちらも確認します。APR、APR-util、Serf、OpenSSL、SQLite、glibc、libstdc++、BDB等は OS 側です。これらをステージにコピーしません。ライブラリ要件は配布候補のビルドで決まり、全Linuxディストリビューションへの対応を意味しません。
- Debian sid amd64 の Subversion 1.15.0-3 を Debian 13 ホストで隔離検証する場合、少なくとも glibc 2.38 と libstdc++6 14 相当、および候補がリンクする OS ライブラリが必要です。APR/APR-util/Serf を OS に追加せず試す場合は、隔離展開した共有ライブラリだけを検証プロセスの検索パスに設定できます。JNI/libsvn の別コピーをその検索パスに混ぜる必要はありません。
- p2 導入・再起動後に SVN リポジトリビューを開き、JavaHLが利用可能なことを確認します。既存の作業コピーに影響しない使い捨てのローカルリポジトリで、チェックアウト、コミット、別作業コピーへの更新を試します。配布の前には実機で HTTPS 認証も確認してください。

### 起動時に同梱 JavaHL が使えない場合

「ウィンドウ」→「ビューの表示」→「エラー・ログ」で `jp.updateit.subclipse.javahl` の最初のエラーを開きます。`Bundled JavaHL is unavailable:` に続く原因を確認してください。例えば `libapr-1.so.0` が見つからない場合は、Eclipse を起動した環境で APR を利用できるかを確認します。同じ初期化失敗は、可用性を再確認しても繰り返し記録されません。依存を整えたら Eclipse を再起動してください。

確認には使い捨ての環境を使います。検証用の検索パスにだけ APR を用意した構成で、そのパスを渡さず起動し、同じプロセスで JavaHL の利用可否を複数回確認します。利用不可で、原因を含むエラーがワークスペースの `.metadata/.log` に1件だけ記録されることを確認します。OS のライブラリを削除する必要はありません。次に検索パスを戻して別のワークスペースで起動し、同エラーが出ずに SVN を操作できることを確認します。

## リリースビルドでの JavaHL 同梱（udi-javahl 連携）

JavaHL は別リポジトリ [udi-javahl](https://github.com/updateit-co-jp/udi-javahl) がビルドし、Subversion の版と同じタグ（例 `v1.15.0`）の Release に OS 別 ZIP（`javahl-<版>-<os>-<cpu>.zip`）として公開します。このリポジトリの [`build.yml`](../../.github/workflows/build.yml) は、PR でも同梱用 ZIP の組み立てと内容を検証します。タグ／Release／`workflow_dispatch` の実行では、検証した ZIP を Release にも添付します。

1. `javahl-release.properties` が固定する `tag` の ZIP を `fetch-javahl.sh` で取得し、固定した SHA-256 と照合（未固定・不一致は失敗。`latest` は使わない）。
2. `stage-linux.sh --run-smoke` で `svnapi.javahl` / Linux フラグメントに配置し、`-Pjavahl-linux` でビルド。
3. 通常の更新サイト ZIP（`subclipse-<tag>.zip`）に加え、JavaHL 入り更新サイト ZIP（`subclipse-javahl-<tag>.zip`）を Release に添付。

版を上げるときは、udi-javahl で *Build JavaHL* を実行して Release を作成します。`javahl-release.properties` の `tag` を新しい版に変更してから `bash releng/javahl/fetch-javahl.sh --print-hashes` を実行し、出力で `sha256.*` を更新します。同じ PR で `BundledJavaHL.EXPECTED`、JavaHL のバンドルと feature、および更新サイトのバージョン指定を新しい版にそろえます。

開発候補のフラグメントは Linux x86_64、[macOS Apple Silicon・Intel](macos-candidate.md)、[Windows x86_64](windows-candidate.md) 向けです。対応する OS／CPU の Eclipse でのみ有効になります。Linux の正式ビルドは共通の `build.yml`、macOS は候補 CI、Windows は候補 CI と再配布承認が必要な別の正式ジョブに分かれます。macOS と Windows の候補 CI 合格だけで公開されることはありません。Linux のステージ処理は `patchelf` で同梱 libsvn の検索パスを設定します。
