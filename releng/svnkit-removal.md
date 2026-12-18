# SVNKit 撤廃の出荷前検査

[#1](https://github.com/updateit-co-jp/udi-subclipse/issues/1) の検査手順。配布物からの撤廃は、[#2](https://github.com/updateit-co-jp/udi-subclipse/issues/2) の JavaHL 同梱と [#23](https://github.com/updateit-co-jp/udi-subclipse/pull/23) の JavaHL 限定選択とを組み合わせて検証する。

## 更新サイト ZIP

撤廃後のブランチを JDK 21 と新しい依存キャッシュでビルドする。Tycho が旧 SVNKit 更新サイトを参照せずパッケージ生成まで進むことを確認し、次にリポジトリのルートで実行する。

```sh
./mvnw -B -ntp clean verify
python3 releng/verify-svnkit-free.py releng/update-site/target/*.zip
```

検査は p2 の IU、依存、更新サイト参照（`p2.mirrorsURL`・`p2.mirrorsBaseURL` を含む）に加え、feature／バンドルのメタデータと JAR 内のクラス名・入れ子の JAR を調べる。残存箇所を出力して終了コード 1、メタデータの欠落や破損、p2 XML のルートが `repository` 以外の場合は 2。ライセンス通知や説明文での言及だけは依存とみなさない。外部サイトへアクセスせず、既存の Eclipse にも変更を加えない。

この検査の合格は SVNKit が配布物に残っていないことの確認であり、JavaHL が入っていること、JNI がロードできること、p2 のインストールや更新が通ることは保証しない。既存の Java 21／Eclipse 下限検査は別に行う。バンドル構成が変わる際は `releng/verify-site.py` の期待するバンドル・feature 数も見直す。CI では標準 ZIP と、生成した場合は Linux JavaHL 同梱用の ZIP の両方を検査する。

検査コード自体の回帰試験：

```sh
python3 -B releng/tests/test_svnkit_free_site.py
```

## Eclipse の新規導入・既存環境の更新

対象 OS／アーキテクチャごとに Eclipse の使い捨てコピー、別々の p2 プロファイルとバンドルプール、テスト用ワークスペースと SVN リポジトリを使う。使用する Eclipse／JVM、旧・新 p2 ZIP の SHA-256、本体と SVNKit の p2 バージョンを記録し、ネットワーク上の別の更新サイトが解決を補っていない状態で確認する。

| ケース | 準備と操作 | 合格条件 |
| --- | --- | --- |
| 新規導入 | SVNKit 未導入の Eclipse 4.36 以降に新 ZIP から本体と対象 OS の JavaHL を入れる。 | 旧更新サイトを設定せずに依存が解決する。JavaHL アダプターと対応 JNI を実際にロードし、チェックアウト・更新・差分・コミットが通る。 |
| SVNKit 導入済みから更新 | 旧 ZIP から本体と SVNKit を入れ、旧クライアントを選んだワークスペースを使う。本体を新 ZIP の版に更新し、JavaHL を導入して再起動する。 | 本体の p2 更新が通る。既存作業コピー、登録リポジトリ、設定を維持して JavaHL で操作できる。旧設定やインストール済み拡張が残っても SVNKit を初期化しない。 |
| SVNKit を p2 の独立したインストール項目として保持 | 旧 `org.tigris.subversion.clientadapter.svnkit.feature.feature.group` を独立して導入してから、同じ手順で本体と JavaHL を更新する。更新前後で [p2 director のルート一覧](https://help.eclipse.org/latest/topic/org.eclipse.platform.doc.isv/guide/p2_director.html) とプラグイン状態を確認する。 | 残存する旧 feature を強制削除しない。残っていても本体は JavaHL を使い、新 ZIP は旧 feature や外部の SVNKit を要求しない。旧 feature の互換性が更新を妨げる場合は、その条件と対処を記録して出荷前に解消する。 |
| JavaHL が使えない | 隔離した試験環境で JavaHL 未導入、または JNI が導入されていない状態をそれぞれ用意する。 | Eclipse の起動とチーム → SVN の設定が利用できる。SVN 操作には JavaHL の導入案内が出て、既存の SVNKit に戻らない。 |

既存作業コピーの形式は暗黙に変更しない。更新の確認には配布 ZIP を使い、手作業で構成した Eclipse での SVN 操作だけを合格としない。資格情報や本番の作業コピーは使用しない。

旧本体（例：dev1）に JavaHL feature だけを追加しても移行にはならない。旧本体も
`4.3.5` のため、数値版だけでは JavaHL 専用の本体と区別できない。同梱 JavaHL
ホストは p2 で専用本体が提供する capability を要求し、旧本体との組み合わせを拒否する。
更新時は、本体と対象 OS の JavaHL feature を同じ操作で切り替える。p2 director では
`-listInstalledRoots` で本体 IU の完全な旧版を確認し、その版の本体を
`-uninstallIU`、新しい本体と JavaHL feature を `-installIU` に指定して
**1 回の呼び出し**で実行する。独立して導入した旧 SVNKit feature は削除対象に含めない。

Windows x86_64 と macOS（Apple Silicon・Intel）の候補 CI は、dev1 の本体だけの環境と、本体に加えて旧 SVNKit feature を独立して導入した環境を分けて更新する。後者の依存はテスト時だけ固定コミットから取得し、候補のビルド・インストール・公開には使わない。更新前に旧実装で作ったローカル作業コピーに未コミットの編集を残し、更新後に旧 feature の版と登録リポジトリが保たれ、同梱 JavaHL でその編集をコミットして別作業コピーに反映できることを確認する。
