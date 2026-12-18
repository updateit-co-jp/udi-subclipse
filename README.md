# udi-subclipse  [![Build Status](https://github.com/updateit-co-jp/udi-subclipse/actions/workflows/build.yml/badge.svg)](https://github.com/updateit-co-jp/udi-subclipse/actions/workflows/build.yml)

Eclipse 用の Subversion チームプロバイダーです。[Subclipse](https://github.com/subclipse/subclipse) から派生し、[update it, Inc.](https://www.updateit.co.jp/) が独自に開発・保守しています。

## 開発方針

- **上流とは独立して開発します。** GitHub 上の「N commits ahead of subclipse/subclipse:master」や Contribute ボタンは、フォーク関係が登録されているために表示されるものです。上流へ Pull Request を送ることは想定していません。
- **SVN クライアントは JavaHL を直接使う方針です。** SVNKit への依存は段階的に取り除きます。
- 不具合報告と要望は、このリポジトリの [Issues](https://github.com/updateit-co-jp/udi-subclipse/issues) へお寄せください。このフォークの問題を上流の Subclipse へ問い合わせないでください。

## 動作要件

- Eclipse の起動に **Java 21 以上**が必要です。ワークスペースの各プロジェクトで設定する Java のバージョンとは別です。
- 対応する下限は **Eclipse Platform 4.36 (2025-06)** です。4.35 でも Java 21 は使用できますが、[Codex for Eclipse](https://github.com/updateit-co-jp/codex-for-eclipse-plugin) と検証基準を揃えるため 4.36 を採用しています。4.35 以前の IDE では先に Eclipse を更新してください。
- この下限は本体とオプションの各 feature に適用します。Graph は GEF、Mylyn 連携は Mylyn 4.7 以降の 4.x 系が必要です。
- 標準の更新サイトに含まれるのは本体・Graph・Mylyn 連携です。SVNKit のアダプターは含みません。SVN 操作には Eclipse 用の JavaHL アダプターと、実行環境に合ったネイティブライブラリが別途必要です。
- JavaHL 同梱版は Linux GTK x86_64 向けです。APR、Serf などの共有ライブラリは OS が提供します。同梱版では Eclipse を起動する環境にこれらのライブラリが必要です。

## 構成

| 場所 | 内容 |
| --- | --- |
| `bundles/` | プラグイン本体。`subclipse.core` / `subclipse.ui` / `subclipse.merge` / `subclipse.graph` / `subclipse.mylyn` / `subclipse.doc`、SVN API 層の `svnapi.core`、同梱 JavaHL アダプターの `svnapi.javahl` |
| `features/` | Eclipse feature。`feature.subclipse`(本体)、`feature.graph`、`feature.mylyn` |
| `releng/` | ビルド・検証・配布用の設定。更新サイト、JavaHL、リリース、テスト、検証スクリプトなど |
| `docs/` | ドキュメント([対応ソースの案内](docs/release-source.md)) |

## インストール

[リリース](https://github.com/updateit-co-jp/udi-subclipse/releases) から更新サイトの ZIP を取得し、Eclipse の「ヘルプ」→「新規ソフトウェアのインストール」→「追加」→「アーカイブ」で選択します。

- `subclipse-<tag>.zip` は標準の更新サイトです。
- `subclipse-javahl-<tag>.zip` がある場合、Linux GTK x86_64 では同梱版を選べます。Subclipse 本体と「udi-subclipse JavaHL (Linux x86_64)」をインストールします。共有ライブラリと起動時のエラーの調べ方は [JavaHL の案内](releng/javahl/README.md) を参照してください。
- `subclipse-dropins-<tag>.zip` は管理者が Eclipse の `dropins/` に展開する本体用 ZIP です。Graph、Mylyn 連携、SVN クライアントアダプターは収録しません。SVN を使う場合は対応する JavaHL アダプターとネイティブライブラリを別途導入してください。
- ZIP に対応する `.zip.sha256` がある場合は、同じディレクトリに保存し、`sha256sum -c <ファイル名>.zip.sha256` で照合できます。

この更新サイトは、旧環境に別途インストールされた SVNKit を自動で削除しません。既存の Eclipse を更新する場合は、必要な JavaHL が利用できることを先に確認してください。

## ビルド

JDK 21 に `JAVA_HOME` と `PATH` を合わせ、リポジトリのルートで次を実行します。Maven Wrapper が Maven 3.9.11 を取得します。Tycho は 5.0.3、ビルド対象は Eclipse 2025-06 のリリース時点のリポジトリに固定しています。

```sh
./mvnw -B -ntp clean verify
python3 releng/verify-site.py
```

- Windows では `mvnw.cmd` を使用してください。
- 生成物は `releng/update-site/target/*.zip` です。
- [ビルド用 Maven Wrapper の変更点とライセンス](.mvn/wrapper/README.md)は、配布するプラグインの案内と分けて記載しています。
- Linux x86_64 の CI ではさらに `bash releng/verify-platform.sh` を実行します。公式の Eclipse Platform を一時展開し、同じ Java 21 で本体の ZIP を 4.35 で拒否、4.36 で導入できることを p2 director で確認します。既存の Eclipse には触れません。

## ソースとライセンス

このリポジトリは [update it, Inc.](https://www.updateit.co.jp/) が運営しています。EPL 対象部分のソースはこのリポジトリにあり、ライセンスは [Eclipse Public License 1.0](LICENSE.md) です。同梱する第三者素材にはそれぞれの条件が適用されます。

[配布リリース](https://github.com/updateit-co-jp/udi-subclipse/releases) の更新サイト ZIP に対応するソースは、同じタグの **Source code** から取得できます。CI の成果物は、作成した Actions 実行のコミットを参照してください。配布時の確認手順は [対応ソースの案内](docs/release-source.md) にまとめています。

## 上流について

このプロジェクトは [Subclipse](https://github.com/subclipse/subclipse) をもとにしています。上流の Eclipse Marketplace 向け更新サイトや SVNKit の配布案内は、このフォークの配布先・動作要件とは無関係です。
