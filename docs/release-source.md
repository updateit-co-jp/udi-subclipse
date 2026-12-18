# 配布するバイナリとソースの対応

配布物の画像については、[収録先と出所の照合手順](release-images.md)も参照してください。

udi-subclipse は、[Subclipse](https://github.com/subclipse/subclipse) のフォークです。
フォークでの変更は [updateit-co-jp/udi-subclipse](https://github.com/updateit-co-jp/udi-subclipse) のコミット履歴で確認できます。
EPL 対象部分には [Eclipse Public License 1.0](../LICENSE.md) が適用されます。
同梱される第三者のコード・画像等は、それぞれの通知・ライセンスに従います。

## UI に残る旧 Eclipse の表示

UI 内の [4 つのソースファイル](../bundles/subclipse.ui/src/org/tigris/subversion/subclipse/ui/internal/)（`ContainerCheckedTreeViewer.java`、`GlobalRefreshResourceSelectionPage.java`、`TeamAction.java`、`Utils.java`）には、[取り込み時](https://github.com/subclipse/subclipse/commit/4865a370b6cbcf69eed49485703697555c04e454)から IBM ほかの著作権表示と Common Public License 1.0 への参照があります。

[CPL 1.0 本文](../bundles/subclipse.ui/about_files/cpl-v10.html)は、ヘッダーが参照する [Eclipse 公表版](https://www.eclipse.org/legal/cpl/cpl-v10.html)を、EPL を後継版とする 2009 年の注記も含めて収録したものです。導入後は、Eclipse の［インストール詳細］→［プラグイン］で `org.tigris.subversion.subclipse.ui` を選び、プラグイン情報から参照できます。既存の権利表示や適用条件を変更するものではありません。

## 入手する人

- **リリース**: ダウンロードした更新サイト ZIP の[リリースページ](https://github.com/updateit-co-jp/udi-subclipse/releases)を開き、同じタグに付いている **Source code (zip)** または **Source code (tar.gz)** を取得してください。複数の plug-in を含む更新サイトは、単独の plug-in のバージョンではなくリリースタグから特定します。
- **CI の成果物**: ZIP をダウンロードした [Actions の実行](https://github.com/updateit-co-jp/udi-subclipse/actions)で、実行対象のコミットを開いてください。最新の `master` ではなく、その SHA のソースが対象です。
- **別のサイトやミラー**: 配布元の表示から、このフォークのリリースタグまたはコミットを特定してください。わからない場合は、リポジトリ、タグまたは SHA、更新サイト ZIP の名前を配布元に確認してください。

## 配布する人

1. 配布するバイナリを作ったこのフォークのコミット SHA を記録します。EPL 対象の修正とビルドに使ったソースをそのコミットから取得できることを確認します。
2. リリースタグをそのコミットに固定し、同じリリースにバイナリと対応ソースの入手先を掲載します。GitHub が同じタグから生成するソースアーカイブを利用できます。別ビルドの ZIP を添付したり、公開済みタグを付け替えたりしないでください。
3. p2 サイトやミラーを単独で公開する場合も、公開されたサイトから該当するリリースタグまたはコミットのソースに到達できるようにします。パッケージ内の About とライセンス案内、第三者の原文や出所の表示を確認します。

## svnClientAdapter の外部 JAR

配布する Eclipse バンドルの版は、内包するライブラリの版とは異なります。下表の 2 点はこのリポジトリで再ビルドしていません。いずれも JAR 内の Maven POM で Apache License 2.0 を指定しており、インストール後も各バンドルの `about.html` から上流の固定版と `about_files/svnclientadapter-LICENSE.txt` を参照できます。

| 収録先 | ファイルと版 | このフォークでの収録履歴 | 上流の照合先 |
| --- | --- | --- | --- |
| 標準・JavaHL 同梱候補の `org.tigris.subversion.clientadapter` | `lib/adapter-base-1.10.0.jar` | [3a746029](https://github.com/updateit-co-jp/udi-subclipse/commit/3a7460293813bfa1fe05f64675f6013b8567e2b4) | [base 1.10.0](https://github.com/subclipse/svnclientadapter/tree/a6a52ea29d3ad6ed112f0d0f12c886472768daf8/base) |
| JavaHL 同梱候補の `jp.updateit.subclipse.javahl` | `lib/adapter-javahl.jar`（`vendor/adapter-javahl-1.9.4.jar` のコピー） | [a165d572](https://github.com/updateit-co-jp/udi-subclipse/commit/a165d57229720d909094601c9a6f36674d5b917b) | [javahl 1.9.4](https://github.com/subclipse/svnclientadapter/tree/46a8fce5b3d75c561dfd1e93aae3a4206b0d0492/javahl) |

上流の照合先は JAR 内の POM とバイト単位で一致し、各モジュールの Java ソースのパスは JAR 内のトップレベルクラス名と一致しました。両版の [LICENSE.md](https://github.com/subclipse/svnclientadapter/blob/a6a52ea29d3ad6ed112f0d0f12c886472768daf8/LICENSE.md) は同一です。両 JAR と上記の固定版のソースツリーに独立した NOTICE ファイルはありません。この照合はバイナリを同じソースから再現できたことを意味しません。

Eclipse の「インストール詳細」からプラグインの About を開くと、JAR 内の `about.html` と `about_files/` がローカルに展開されます。EPL 1.0 の対象部分については、このフォルダー内の `epl-v10.html` から、標準 feature と同じ本文をオフラインで参照できます。第三者のライセンスは別に確認してください。

出荷候補の ZIP で次を実行すると、収録した JAR と上流のライセンス原文の SHA-256、About の版・出所・リンクを確認できます。依存を更新する際は出所と NOTICE の有無を改めて調べてください。

```bash
python3 releng/verify-adapter-notices.py releng/update-site/target/*.zip
# JavaHL 同梱候補をビルドした場合のみ
python3 releng/verify-adapter-notices.py --javahl releng/javahl-site/target/*.zip
```

Apache Subversion の `svn-javahl.jar`、JNI と共有ライブラリは別の配布物です。これらの来歴と再配布条件は[候補の準備手順](../releng/javahl/README.md)に従い、候補ごとに確認します。ビルド専用の Maven Wrapper は上記の p2 バンドルに含めません。

参考: [EPL 1.0 §3](https://www.eclipse.org/legal/epl/epl-v10.html) ・ [GitHub リリースとタグのソースアーカイブ](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
