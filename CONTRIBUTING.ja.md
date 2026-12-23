# 貢献ガイド

[English](CONTRIBUTING.md)

製品情報の報告とファイルの編集は、日本語と英語のどちらでも受け付けています。
JSONを編集できない場合は、GitHubのフォームから製品名と気づいた内容を報告するだけで構いません。

## 製品情報を報告する

[製品の追加と修正フォーム](https://github.com/KatsuraIwamoto/z-mount-product-database/issues/new?template=data-correction.yml)には、次の内容を分かる範囲で記載してください。

1. 製品名とブランド
2. レンズと関連光学製品、マウントアダプターのどちらに関する報告か
3. 気づいた誤りや不足、または未収録だと思った内容
4. メーカーまたはブランドの公式製品ページ、仕様書、マニュアルなどのURL
5. ページ内の確認箇所、地域差、未確定な点などの補足

収録対象か判断できない場合や、情報源を見つけられない場合も報告できます。
収録判断を確定できない候補製品は、要確認（`needs-review`）の調査結果データとして残し、確認を続けます。

タブ、画像、脚注に情報がある場合は、ページ内のどこで確認できるかをお知らせください。
Issueでの報告にあたって、ほかのサイトまで調べる必要はありません。

Issueに第三者の文章、画像、ロゴなどを含める場合は、権利者、出典、利用条件、許諾の対象外となる部分を記載してください。

AIを使って報告文を整えても構いません。
ただし、URL、製品名、数値などの事実は推測させず、確認できた内容だけを投稿してください。

配布データの生成、リポジトリ検証、JSON Schema、ドキュメントサイトに関する不具合は、[不具合報告フォーム](https://github.com/KatsuraIwamoto/z-mount-product-database/issues/new?template=bug-report.yml)から報告してください。

## ファイルを直接編集する

製品を調査する場合は、[製品ページと画像の確認手順](https://katsuraiwamoto.github.io/z-mount-product-database/ja/research/#check-product-sources)に従ってください。
公式情報と正規代理店の資料で確認できない項目や不足する画像があれば、調査ガイドに記載した大手販売店の製品ページと画像も確認します。
販売店の情報は不足する項目の補完に限って使い、販売店のページを公式製品ページとしては扱いません。

変更内容に応じて、次の表から編集するファイルを選びます。

| 変更する内容 | 編集するファイル |
| --- | --- |
| レンズと関連光学製品の収録判断、情報源、未解決事項 | `research/results/lenses/<brand-directory>/<result-id>.json` |
| レンズと関連光学製品の製品情報 | `data/records/lenses/<brand-id>/<product-id>.json` |
| マウントアダプターの収録判断、情報源、未解決事項 | `research/results/adapters/<brand-directory>/<result-id>.json` |
| マウントアダプターの製品情報 | `data/records/adapters/<brand-id>/<adapter-id>.json` |
| メーカーID、ブランドID、対応する表示名 | `data/product-manufacturer-brand-registry.json` |
| マウントシステムIDと表示名 | `data/mount-system-registry.json` |

`reviewedOn`は、現在の判断と対象の情報源を再確認した後に限って更新します。
`checked`を変更しただけでは、再確認したことにはなりません。
両データセットで最も新しい`reviewedOn`が`config/versions.json`の`dataVersion`より後なら、[生成前にデータバージョンを更新](https://katsuraiwamoto.github.io/z-mount-product-database/ja/development/#workflow)してください。

候補製品の調査内容は、製品ごとに一つの調査結果データへ記録します。
収録（`included`）と判断した製品には、対応する収録製品データが必要です。
除外（`excluded`）または要確認（`needs-review`）では、収録製品データを作成しません。
収録条件を満たしていても、[不明な必須仕様をスキーマで表せない場合](https://katsuraiwamoto.github.io/z-mount-product-database/ja/research/#unknown-required-specs)は、その製品の登録・更新を保留します。

正式な製品名と、根拠となる情報源で確認できた値を記録してください。
情報源で確認できない値を推測したり、矛盾する複数の値から一つを独断で選んだりせず、未解決事項を`unresolved`に記録します。
項目の省略、`null`、空配列、`false`は、それぞれ異なる状態を表します。

`dist/`の配布データと`PRODUCTS.md`は生成ファイルです。
直接編集せず、変更内容に対応する調査結果データ、収録製品データ、またはレジストリを修正してから再生成してください。

詳しい手順は、次のページを参照してください。

- [製品情報の報告と編集](https://katsuraiwamoto.github.io/z-mount-product-database/ja/contribute/)
- [調査結果データ](https://katsuraiwamoto.github.io/z-mount-product-database/ja/research/)
- [値の読み方](https://katsuraiwamoto.github.io/z-mount-product-database/ja/value-rules/)
- [JSON Schemaリファレンス](https://katsuraiwamoto.github.io/z-mount-product-database/ja/reference/schemas/)

本プロジェクトがGitHub Releasesで初めて正式公開した製品の`id`は、製品名、ブランド、仕様、製品種別を訂正する場合も変更しません。
公開済みの製品IDを別の製品に割り当てたり、削除後に再利用したりしないでください。
GitHub Releasesでの初回正式公開より前は、作業中のIDをレビューで訂正できます。

製品調査には、ChromeとEdgeの拡張機能`Z Product Compare`も利用できます。
[導入と操作方法](https://katsuraiwamoto.github.io/z-mount-product-database/ja/development/#z-product-compare)は、開発と検証のページで説明しています。

## 初めてのPull Request

1. リポジトリをフォークし、そのフォークをローカルへクローンします。
2. 作業用ブランチを作成します。
3. uv 0.14.0以降をインストールし、`uv sync --locked`で環境を準備します。編集前に`uv run --locked tools/check.py`と`uv run --locked tools/docs.py`を実行して、変更前の状態に問題がないことを確認します。
4. 必要なファイルを編集し、後述の検証を実行して、意図したソースと生成ファイルの差分だけをコミットします。
5. ブランチをプッシュしてPull Requestを作成し、変更内容に応じて[必要な情報](#pull-requestを送る)を記載します。

## 収録範囲を確認する

現在の収録対象は、レンズと関連光学製品、およびマウントアダプターです。
カメラは現在の収録対象外です。将来カメラのデータを追加する場合は、独立したデータセットとします。

レンズと関連光学製品では、Zマウントへ直接装着する製品と、Zマウント用アダプターを同梱した製品、そのレンズまたは製品シリーズ専用のZマウント用アダプターを使用する製品を収録します。
マウントアダプターでは、他の交換レンズマウントからZマウントへの変換を主目的とする製品を収録します。
初期のアダプターデータは、基本情報、変換するマウント、電子機能、光学系、機構、寸法と重量を対象とします。
レンズ、カメラ、ファームウェアの組み合わせごとの大規模な互換性一覧は含めず、レンズデータとは別のJSON Schemaを使います。

収録製品データを作成するには、製品の発売発表または販売確認が必要です。
開発発表だけの場合は、要確認の調査結果データとして残します。

詳しい条件は、[収録範囲と考え方](https://katsuraiwamoto.github.io/z-mount-product-database/ja/overview/)を参照してください。
情報源の優先順位と記録方法は、[調査結果データ](https://katsuraiwamoto.github.io/z-mount-product-database/ja/research/)で説明しています。

## 変更を検証する

uv 0.14.0以降を使います。uvがPython 3.15と`uv.lock`に記録された依存パッケージを用意します。
環境の準備は、[開発と検証](https://katsuraiwamoto.github.io/z-mount-product-database/ja/development/)を参照してください。

JSONを整形し、配布データと製品一覧を再生成して差分を確認します。

```bash
uv run --locked tools/format_json.py
uv run --locked zproduct-generate
git diff -- dist PRODUCTS.md
```

生成ファイルに意図した変更だけが含まれることを確認します。
`check.py`を実行する前に、[配布データの掲載例](https://katsuraiwamoto.github.io/z-mount-product-database/ja/development/#distribution-examples)を照合し、値が変わった箇所を日本語版、英語版の順に手作業で更新します。
その後、リポジトリを検証し、ドキュメントをビルドします。

```bash
uv run --locked tools/check.py
uv run --locked tools/docs.py
```

生成ファイルは、実際に差分があるものだけを変更元のファイルと同じPull Requestに含めます。

日英両版がある文書を変更する場合は、同じPull Requestで両版を更新し、意味が一致することを人が確認します。
各文書の基準版と検証方法は、[ドキュメントの保守](https://katsuraiwamoto.github.io/z-mount-product-database/ja/development/#documentation-maintenance)を参照してください。

## Pull Requestを送る

すべてのPull Requestに、変更内容と理由、未解決事項（なければ「なし」）、実行した検証と結果を記載します。
変更内容に応じて、次の情報も記載してください。

| 変更内容 | 追加で記載する情報 |
| --- | --- |
| 製品データを変更した | 根拠に使った各情報源のURLと、そこで確認した内容 |
| 第三者の文章、画像、ロゴなどを含めた | 権利者、出典、利用条件、許諾の対象外となる部分 |
| 翻訳を更新した | 基準版のファイル名または翻訳元のコミット |

## ライセンス

調査結果データ、収録製品データ、レジストリへの貢献にはCC BY 4.0が適用されます。
コード、JSON Schema、テスト、ツール、設定、ドキュメントへの貢献にはMIT Licenseが適用されます。
貢献者自身が、該当するプロジェクトのライセンスで提供する権限を持つ内容だけを提出してください。
Issueに調査資料として添付した画像などは、そのまま公開文書へ転載しません。
詳しい適用範囲は、[ライセンス](https://katsuraiwamoto.github.io/z-mount-product-database/ja/license/)と[LICENSING.md](LICENSING.md)を参照してください。
