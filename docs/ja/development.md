# 開発と検証

このページは、プロジェクトのデータや実装を変更し、生成と検証を行う開発者向けのガイドです。
データの変更に加え、JSON Schema、コード、ドキュメントの変更も対象とします。
このプロジェクトで初めて作業する場合は、[必要な開発環境](#development-environment)と[変更の基本手順](#workflow)を先に確認してください。
コマンド一覧以降は、作業内容に応じて参照できます。
配布データを利用するだけの場合は、[配布データを使う](use-data.md)を参照してください。

<div class="grid cards" markdown>

-   :material-check-decagram-outline:{ .lg .middle } **変更を検証する**

    ---

    ソースを修正し、生成ファイルの更新、リポジトリ検証、ドキュメントのビルドまでを順に実行します。

    [変更の基本手順](#workflow)

-   :material-book-open-page-variant:{ .lg .middle } **ドキュメントを確認する**

    ---

    日本語版と英語版をまとめて表示するか、編集中の言語だけを自動更新します。

    [ローカルでの確認方法](#docs-preview)

-   :material-compare-horizontal:{ .lg .middle } **製品情報を比較する**

    ---

    情報源を開いたまま、記録済みのデータとリポジトリ検証の結果を確認します。

    [Z Product Compareの使い方](#z-product-compare)

</div>

## 必要な開発環境 { #development-environment }

[uv](https://docs.astral.sh/uv/getting-started/installation/) 0.14.0以降をインストールし、リポジトリのルートで次のコマンドを実行します。

```bash
uv sync --locked
```

uvは`.python-version`で指定したPython 3.15を使い、必要に応じてダウンロードします。
`.venv`に開発用とドキュメント用の依存パッケージをインストールします。
以降のコマンドもリポジトリのルートで実行します。仮想環境を手動で有効にする必要はありません。

`--locked`を付けると、`uv.lock`がない場合や`pyproject.toml`の変更を反映する必要がある場合に処理が止まります。
依存関係を変更したときは`uv lock`を実行し、`uv.lock`の差分を確認して同じPull Requestに含めます。

## 変更の基本手順 { #workflow }

変更対象のソースファイルを編集します。
変更内容に対応するJSONファイルは、[ファイルを直接編集する](contribute.md#direct-edit)で確認できます。
調査結果を変更した場合は、生成前に両データセットを通じて最も新しい`reviewedOn`（`YYYY-MM-DD`）を確認します。
その日付が`config/versions.json`の`dataVersion`より後なら、Pull Requestの検証用に`dataVersion`をその日付（`YYYY.MM.DD`）に暫定的に更新します。
公開時は[日本時間のリリース日](#generation-and-release)を使います。

!!! warning "生成ファイルは直接編集しません"

    `dist/`にある三つの配布データと`PRODUCTS.md`は、収録製品データなどから自動生成されます。
    対応するソースファイルを修正してから、`uv run --locked zproduct-generate`で更新してください。

まず、ソースJSONを整形し、三つの配布データと製品一覧を再生成して差分を確認します。

```bash
uv run --locked tools/format_json.py
uv run --locked zproduct-generate
git diff -- dist PRODUCTS.md
```

収録製品データを変更した場合は、レンズならFull版とLight版、マウントアダプターならFull版に加えて、`PRODUCTS.md`の差分も確認します。
意図した変更だけが含まれることを確認し、`check.py`を実行する前に[配布データの掲載例](#distribution-examples)を必要に応じて更新します。

`check.py`でコード、ソースJSON、ライセンス、リポジトリ全体の整合性を検証し、Pythonのテストを実行します。
続いて、`docs.py`で日英のドキュメントをビルドします。

```bash
uv run --locked tools/check.py
uv run --locked tools/docs.py
```

### 配布データの掲載例を更新する { #distribution-examples }

`zproduct-generate`はドキュメントを更新しません。
再生成した`dist/`の各JSONと掲載例を照合し、値が変わった箇所を`docs/ja/`、`docs/en/`の順に手作業で修正します。
どちらのページも、例の説明文に記載したデータバージョンを確認してください。

- `use-data.md`では、三つの配布データの[ルートのメタデータ](use-data.md#root-metadata)と、レンズFull版の[読み込み例の出力](use-data.md#read-data)を確認します。
- [`data-model.md`](data-model.md)では、レンズFull版とマウントアダプターFull版の`dataVersion`、`datasetVariant`、`recordCount`を照合します。例に使った製品や表示名が変わった場合は、該当する抜粋と説明も更新します。

| 変更内容 | 確認する差分 |
| --- | --- |
| 収録製品の追加・削除 | 対象の配布データの`recordCount`と`contentHash`。レンズFull版の先頭の製品が変われば、出力例の`firstProduct`も更新します。 |
| 製品仕様の訂正、レジストリの表示名の変更 | 製品配列や`referenceData`が変わった配布データの`contentHash`。レンズFull版だけに含まれる仕様の訂正では、Light版のハッシュ値は変わりません。 |
| 調査結果のみの変更 | `dataVersion`が同じなら、`PRODUCTS.md`だけが変わる場合があります。 |
| `dataVersion`のみの変更 | 三つの配布データの`dataVersion`と`PRODUCTS.md`のリンクが変わります。`recordCount`と`contentHash`は変わりません。 |

JavaScriptの読み込み例は、`check.py`や[Z Product Compareの操作テスト](#review-interaction-tests)とは別にテストします。
Node.js 22以降の標準ライブラリだけを使います。

```bash
node --test tests/distribution-examples.test.mjs
```

### 失敗した場合

生成処理は入力を先に検証し、三つの配布データと製品一覧を一時ファイルへ書き出してから置き換えます。
置き換え中にエラーや割り込みが発生すると、更新したファイルを逆順にたどり、元の内容とアクセス権の復元を試みます。
今回新しく作成したファイルは削除の対象です。更新後に削除されたファイルや、別のファイルに差し替えられたものは復元の対象外です。
復元や一時ファイルの削除に失敗した場合は、更新時のエラーとともに、失敗した処理と対象のパスが表示されます。
OSやプロセスが強制終了して復元処理を実行できなかった場合は、`uv run --locked zproduct-generate`を再実行して生成ファイルを揃えてください。

`zproduct-generate`と`zproduct-validate`は、製品データの検証前にJSON Schemaの構造と`$ref`の参照先を確認します。
スキーマの構造に誤りがある場合や、`$ref`の参照先がオブジェクトでも真偽値でもない場合は、`invalid Draft 2020-12 schema`と表示して停止します。
エラーに示されたファイルの該当項目や参照先を修正してから再実行してください。

`uv run --locked tools/check.py`は複数の検証を順に実行し、最初の失敗で停止します。
エラーが出た箇所以降の検証は実行されません。
失敗箇所を修正した後に`check.py`全体を再実行してください。

| 停止した処理 | 最初に確認する箇所 |
| --- | --- |
| `format_json.py`または`zproduct-generate` | エラーに示されたソースJSON、JSON Schema、設定。生成ファイルは直接修正しません。 |
| `check.py` | 最初に表示された失敗。個別コマンドで確認した場合も、修正後は`check.py`全体を再実行します。 |
| `docs.py` | 変更したMarkdown、リンク、Zensical設定。日本語版と英語版の両方を確認します。 |

すべての修正後に、[変更の基本手順](#workflow)を先頭から実行します。

## コマンド一覧

通常の変更では`uv run --locked tools/check.py`を実行します。
`check.py`は全件検証を含むすべてのPythonテストを実行するため、環境変数`PYTEST_ADDOPTS`を無視します。
[JavaScriptの読み込み例](#distribution-examples)と[Z Product Compareの操作](#review-interaction-tests)は、`check.py`とは別にテストします。
失敗した検証だけを再実行したい場合は、対応する個別コマンドを使えます。

| コマンド | 役割 |
| --- | --- |
| `uv run --locked tools/format_json.py` | `config/`、`data/`、`research/`、`schemas/`、`tools/`のソースJSONを整形する |
| `uv run --locked tools/format_json.py --check` | ソースJSONの書式を変更せずに検査する |
| `uv run --locked zproduct-generate` | レンズFull版、レンズLight版、マウントアダプターFull版、`PRODUCTS.md`を生成する |
| `uv run --locked zproduct-validate` | JSON Schema自体、ファイル配置、ID、レジストリ参照、ファイル間の対応などをリポジトリ全体で検証する |
| `uv run --locked ruff check .` | Pythonコードの静的解析を行う |
| `uv run --locked ruff format --check .` | Pythonコードの書式を検査する |
| `uv run --locked mypy` | Pythonコードをmypyで型検査する |
| `uv run --locked pytest` | テストを実行する。リポジトリ全体の検証には`zproduct-validate`を1回実行する |
| `uv run --locked tools/check.py` | JSON書式、ライセンス、Pythonコード、テスト、リポジトリ検証をまとめて実行する |
| `uv run --locked zproduct-review` | `Z Product Compare`が使うローカルサーバーを起動する |
| `uv run --locked tools/clean.py` | 生成ファイル、ビルド結果、キャッシュを削除する |
| `uv run --locked tools/docs.py --serve` | 日本語版と英語版をまとめてビルドし、ローカルサーバーを起動する |
| `uv run --locked zensical serve --config-file zensical.ja.toml` | 日本語版を自動更新するローカルサーバーを起動する |
| `uv run --locked zensical serve --config-file zensical.en.toml` | 英語版を自動更新するローカルサーバーを起動する |
| `uv run --locked tools/docs.py` | 日本語版と英語版の公開用サイトをビルドする |

リポジトリのJSONを読み込む際は、重複したオブジェクトキーと`NaN`、`Infinity`、`-Infinity`を拒否します。
小数点や指数を含む数値は、浮動小数点数に変換して読み込みます。
このとき、`1e400`のように無限大になる値や、`1e-400`のようにゼロではないのにゼロに丸められる値も拒否します。
`-0.00E-400`のように、浮動小数点数のゼロを表す値は受け付け、符号を保持します。
この検査は、収録製品データだけでなく、調査結果、設定、JSON Schemaにも適用されます。

## ドキュメントをローカルで確認する { #docs-preview }

日本語版と英語版をまとめて確認する場合は、次のコマンドを実行します。

```bash
uv run --locked tools/docs.py --serve
```

このコマンドは両言語のドキュメントをビルドし、英語版を`/`、日本語版を`/ja/`に配置します。
その後、ビルド結果を表示するローカルサーバーを起動します。
画面右上の言語切り替えも確認できます。
ローカルサーバーは`http://127.0.0.1:8766/`で起動します。

編集中のページを自動更新する場合は、対象言語のZensical開発サーバーを起動します。

```bash
uv run --locked zensical serve --config-file zensical.ja.toml
uv run --locked zensical serve --config-file zensical.en.toml
```

どちらの開発サーバーも`http://127.0.0.1:8766/`で起動します。

公開用のビルドは、次のコマンドで確認します。

```bash
uv run --locked tools/docs.py
```

`docs.py`は、警告がある場合も失敗する公開環境と同じ設定で日本語版と英語版をビルドし、結果を`site/`に出力します。

## ドキュメントを変更する { #documentation-maintenance }

日英で対応する文書は、同じPull Requestで更新します。

| 対象 | 基準版と更新順 |
| --- | --- |
| `docs/ja/`と`docs/en/` | 日本語版を先に修正し、同じ相対パスの英語版を更新する |
| `README.md`と`README.ja.md`、`CONTRIBUTING.md`と`CONTRIBUTING.ja.md` | 英語版を先に修正し、日本語版を更新する |

両言語の説明内容、手順、コード例、リンクが一致していることを人が確認します。
`docs.py`はページ構成やリンクの問題を検出できますが、日英の内容が一致していることまでは検証しません。

`LICENSING.md`やディレクトリ内の`LICENSE`など、日英併記の通知では各英語見出し・段落を対応する日本語の前に置きます。
スキーマ、JSONキー、データ内の説明文は英語を基本とします。

## 情報源とデータを比較する { #z-product-compare }

`Z Product Compare`は、`uv run --locked zproduct-review`でローカルサーバーを起動して使用します。
リポジトリには、ChromeおよびEdge向けの拡張機能が含まれています。
情報源をブラウザで開いたまま、記録済みのデータをサイドパネルに表示できます。
サイドパネルでは、調査結果データと収録製品データを切り替え、リポジトリ検証の結果も確認できます。
レンズと関連光学製品のデータセットと、マウントアダプターのデータセットに対応しています。

[![Z Product Compareの画面例。左側は公式製品ページの表示領域、右側は収録製品データ](assets/images/z-product-compare.webp)](assets/images/z-product-compare.webp)

*Z Product Compareの画面例で、実際の利用時は左側に対応する公式製品ページが表示されます。*

### ローカルサーバーを起動する

リポジトリのルートで次のコマンドを実行します。

```bash
uv run --locked zproduct-review
```

ローカルサーバーは`127.0.0.1:8765`で起動し、リポジトリ内のデータを読み取ります。
データは変更せず、ブラウザも自動では開きません。
調査中は、コマンドを実行したターミナルを開いたままにします。
表示内容はサーバー起動時のスナップショットです。
起動後にリポジトリ内のファイルを変更した場合は、サーバーを停止して`uv run --locked zproduct-review`を再実行し、サイドパネルで再接続します。

### ChromeまたはEdgeに追加する

拡張機能の追加は、使用するブラウザごとに一度だけ必要です。

1. Chromeの`chrome://extensions`またはEdgeの`edge://extensions`を開きます。
2. デベロッパーモードを有効にします。
3. 「パッケージ化されていない拡張機能を読み込む」で`tools/z-product-compare-extension`を選びます。
4. 通常のWebページを開き、拡張機能メニューまたはツールバーから`Z Product Compare`を選びます。

サイドパネルがローカルサーバーへ接続できない場合は、起動コマンドと再接続ボタンが表示されます。

### 製品と情報源を選ぶ

画面上部で、レンズと関連光学製品のデータセット、またはマウントアダプターのデータセットを選びます。
表示対象は、「収録済み」「収録製品データなし」「要確認」「除外」「すべて」から選択できます。
続けてブランドと製品を選ぶと、収録判断、判断理由または未解決事項、最終確認日が表示されます。

製品または情報源を選ぶと、利用できる情報源が現在のタブに開きます。
情報源がない調査結果データでは`0 / 0`と表示され、現在のタブは移動しません。
情報源のURLが無効な場合は、記録されたURLを表示し、現在のタブはそのままにします。
ほかの情報源を選んだり、製品データや検証結果を確認したりできます。
選択した条件に合う製品がない場合は、前の製品の表示が消え、コピーと「VS Codeで開く」が無効になります。
製品選択欄の矢印ボタンまたは左右矢印キーを使うと、選択した表示対象の中で前後の製品へ移動できます。
情報源欄の矢印ボタンでは、同じ製品に記録された前後の情報源へ移動できます。

### 記録済みのデータを表示する

収録済みの製品では、収録製品データと調査結果データを切り替えられます。
収録製品データがない候補製品では、調査結果データを表示します。
データは、フィールド一覧またはJSONで表示できます。
空の値の表示とデータ内検索も利用できます。
画面には、現在のリポジトリ検証の結果も表示されます。

### VS Codeでデータを開く

`VS Codeで開く`を選ぶと、表示中の収録製品データまたは調査結果データをVS Codeで開き、製品名がある行へ移動します。
この操作にはVS Codeの`code`コマンドを使用します。
macOSで`code`が見つからない場合は、VS Codeのコマンドパレットから`Shell Command: Install 'code' command in PATH`を一度実行してください。

### 表示とキーボード操作

テーマは「システム設定」「ライト」「ダーク」から選べます。
「システム設定」は、OSとブラウザの設定に追従します。
表示言語は英語が初期値で、日本語へ切り替えられます。
テーマと言語の選択内容はブラウザに保存されます。

キーボードでは、`T`でフィールド一覧とJSON、`N`で空の値の表示を切り替えます。
データ内検索では、Enterキーで次の検索結果へ移動します。

### 拡張機能を使わずに開く

単独画面をブラウザで開く場合は、次のコマンドを実行します。

```bash
uv run --locked zproduct-review --open
```

単独画面では、情報源のURLをコピーして別のタブで開きます。
製品データを読み込めない場合は、ローカルサーバーの起動を確認し、「再試行」を選びます。
読み込みに成功するまで、画面にはエラーメッセージが残ります。
サーバーのポートは`uv run --locked zproduct-review --port 9000`のように変更できます。
拡張機能は既定ポート`8765`へ接続します。
別のポートを使う場合は、拡張機能ではなく単独画面を使用してください。

### 操作テストを実行する { #review-interaction-tests }

CIでは、製品や情報源を切り替えた後に前の操作の応答が届く場合などをテストします。
ブラウザとローカルサーバーの応答をテスト内で再現するため、実際のタブやVS Codeは開きません。
手元で同じテストを実行するには、Node.js 22以降で次のコマンドを使います。追加パッケージは不要です。

```bash
node --test tests/review-ui.test.mjs
```

## 生成ファイルと環境を作り直す

生成ファイルとドキュメントのビルド結果を削除して作り直す場合は、次の順序で実行します。

```bash
uv run --locked tools/clean.py
uv run --locked zproduct-generate
uv run --locked tools/docs.py
```

`clean.py`は`dist/`、`PRODUCTS.md`、`site/`、`build/`、各種キャッシュを削除します。
調査結果データ、収録製品データ、レジストリ、JSON Schema、設定は削除しません。
`clean.py`の直後は、Git上で`dist/`と`PRODUCTS.md`が削除された状態になります。
`zproduct-generate`を実行すると、同じ入力から復元されます。

`clean.py`は`.venv`を変更しません。
依存パッケージを再インストールするには、次のコマンドを実行します。

```bash
uv sync --locked --reinstall
```

Pythonパッケージをビルドする場合は、`uv build --out-dir build/packages`を使います。
配布用JSONを保存する`dist/`とは別の場所に出力します。

## 生成処理と公開の制約 {#generation-and-release}

同じ入力からは同じ配布データを生成します。更新に失敗した場合の復元手順と対象範囲は[変更の基本手順](#workflow)を参照してください。
各Full版に含まれる製品データは、対応する収録製品データからレコード単位の`$schema`だけを除いたものです。
マウントアダプターのLight版は、別途承認されるまで追加しません。

レンズLight版の各製品データは、対応するFull版の製品データから、現行スキーマで定めた項目だけを残して作ります。
製品の順序、`id`、`productType`、共通ブロック名、製品種別ブロック名を保ち、残す値と型を変更しません。
配列と値の保持には[レンズFull版とレンズLight版の規則](value-rules.md#lens-full-and-light)を適用します。
既存サイトの移行が別途承認されない限り、Light版に残す項目と要素の選択規則を変更しません。

`referenceData`は[共通レジストリの規則](data-model.md#shared-registries)に従って生成し、レンズFull版とLight版には同じ内容を使います。
二つの基準レジストリを単独のリリース添付ファイルとして公開しません。
`contentHash`の計算には[配布データのハッシュ値の定義](use-data.md)を適用します。
計算対象の数値はRFC 8785のI-JSON要件を満たす必要があり、整数は`-9007199254740991`以上`9007199254740991`以下に限ります。

スキーマにはJSON Schema Draft 2020-12を使います。
レンズとアダプターのデータ構造は別々に定義し、両方に共通して使える公開定義だけを`schemas/shared/`に置きます。
レジストリ検証専用のスキーマは`schemas/internal/`に置き、公開用の`$id`を付けません。
両データセットは`config/versions.json`の同じ`schemaVersion`を使い、公開URLのパスは`lenses/`、`adapters/`、`shared/`に分けます。

リリースタグを作る前に、日英両版の文書と、公開対象のすべてのバージョン付きスキーマを、それぞれのURLで取得できる状態にします。
リリース処理では、リポジトリ内だけで使う`schemas/internal/`を除き、スキーマの取得可否と内容の完全一致を確認します。
公開版の`dataVersion`とGitタグには、日本時間（`Asia/Tokyo`）でのリリース日を`YYYY.MM.DD`形式で使います。接頭辞`v`は付けません。

## JSON Schemaを変更する

JSON Schemaファイルを変更する場合は、[スキーマ変更時の互換性規則](use-data.md#schema-versioning)に従って新しい`schemaVersion`を決めます。
`config/versions.json`と、各JSON Schemaのバージョンを含む`$id`、固定値、参照を同じ版へ更新し、日英のJSON Schemaリファレンスと必要な移行説明も更新します。
その後、[変更の基本手順](#workflow)をすべて実行します。

公開済みのバージョン付きJSON Schemaは上書きも削除もしません。
変更が必要な場合は、新しい`schemaVersion`を使います。

## 関連ページ

- [製品情報の報告と編集](contribute.md)：変更するファイルとPull Requestの手順
- [調査結果データ](research.md)：収録判断、情報源、未解決事項の記録方法
- [データモデル](data-model.md)：調査結果データ、収録製品データ、配布データの関係
- [JSON Schemaリファレンス](reference/schemas/index.md)：型、必須項目、許可される値、条件付き制約
