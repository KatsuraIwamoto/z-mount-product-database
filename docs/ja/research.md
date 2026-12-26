# 調査結果データ

調査結果データは、候補製品ごとに、現在の収録判断とその根拠として使った情報源を記録するJSONデータです。
収録するかどうかを再確認できるように、判断結果だけでなく、最終確認日、情報源、未解決事項も残します。

配布データだけを利用する場合は、このページを読む必要はありません。
製品の収録判断を確認する場合や、調査結果データを編集する場合に参照してください。

## 製品一覧から根拠を確認する {#browse-product-research}

製品情報を確認するだけなら、まず[最新の製品一覧](https://github.com/KatsuraIwamoto/z-mount-product-database/releases/latest/download/PRODUCTS.md)を利用してください。
製品名をページ内検索すると、収録製品の公式製品ページ、調査結果の最終確認日、詳しい調査結果へのリンクを確認できます。
「対応が必要な調査結果」には、要確認の候補製品などについて、最終確認日と確認に使った情報源へのリンクも掲載しています。

最終確認日（`reviewedOn`）は、判断と情報源を最後に確認した日です。
製品情報がその日以降変わっていないことや、現在の販売状況を保証する日付ではありません。

公式製品ページが残っていない製品では、収録判断や仕様確認に使った代替根拠を調査結果データの`sources`に記録しています。
判断理由、代替根拠、未解決事項まで確認する必要がある場合は、製品一覧の「調査結果」から個別の調査結果を開いてください。
説明文は英語ですが、`decision`が収録判断、`sources`が根拠、`unresolved`が未解決事項を表します。

## 三つの収録判断

調査結果データの`decision.status`には、収録、除外、要確認のいずれかを記録します。

| 収録判断 | 判断ごとの追加必須項目 | 収録製品データ |
| --- | --- | --- |
| 収録（`included`） | `decision.recordId`に収録製品データのIDを記録 | 作成する |
| 除外（`excluded`） | `decision.reason`に収録基準を満たさない理由を記録 | 作成しない |
| 要確認（`needs-review`） | ルート直下の`unresolved`に、次に確認する具体的な問いを1件以上記録 | 作成しない |

収録と除外には、判断を裏付ける`sources`が1件以上必要です。
要確認では、`decision`に記録するのは`status`だけです。
要確認でも、確認に使った情報源があれば`sources`に残します。
記録できる情報源が見つからない場合に限り、`sources`を空配列にできます。

## 実際の調査結果データ

次のJSONは、実際の調査結果データから説明に必要な項目と配列の要素を抜き出したものです。
掲載例は完全なファイルではありません。
収録の例にはマウントアダプターのMount Adapter FTZ IIを、除外と要確認の例にはレンズの候補製品を使います。

=== "収録（included）"

    Mount Adapter FTZ IIを例に、収録と判断した調査結果データを説明します。

    参照元：`research/results/adapters/nikon/mount-adapter-ftz-ii.json`

    ```json
    {
      "$schema": "../../../../schemas/adapters/research-result.schema.json",
      "id": "mount-adapter-ftz-ii",
      "subject": {
        "manufacturerId": "nikon",
        "brandId": "nikon",
        "name": "Mount Adapter FTZ II"
      },
      "reviewedOn": "2026-09-16",
      "decision": {
        "status": "included",
        "recordId": "mount-adapter-ftz-ii"
      },
      "sources": [
        {
          "url": "https://imaging.nikon.com/imaging/lineup/accessory/camera/ftz_2/",
          "publisherRelationship": "manufacturer-or-brand",
          "sourceType": "product-page",
          "checked": [
            "identity",
            "identity.alternateNames",
            "officialProductPages",
            "mountConfigurations",
            "electronics",
            "mechanisms",
            "physical.dimensionMeasurements",
            "physical.weightMeasurements",
            "physical.officialEnvironmentalProtectionClaims",
            "physical.tripodSupport"
          ]
        },
        {
          "url": "https://downloadcenter.nikonimglib.com/en/products/590/FTZ_II.html",
          "publisherRelationship": "manufacturer-or-brand",
          "sourceType": "support-page",
          "checked": [
            "identity",
            "electronics"
          ],
          "decisionChecks": [
            "availability"
          ]
        }
      ]
    }
    ```

    `recordId`は、対応する収録製品データの`id`を指します。
    調査結果データの`id`、`recordId`、収録製品データの`id`は一致します。

=== "除外（excluded）"

    50mm F1.2 DG DN | Artを例に、除外と判断した調査結果データを説明します。

    参照元：`research/results/lenses/sigma/sigma-50mm-f1p2-dg-dn-art.json`

    ```json
    {
      "$schema": "../../../../schemas/lenses/research-result.schema.json",
      "id": "sigma-50mm-f1p2-dg-dn-art",
      "subject": {
        "manufacturerId": "sigma",
        "brandId": "sigma",
        "name": "50mm F1.2 DG DN | Art"
      },
      "reviewedOn": "2026-10-09",
      "decision": {
        "status": "excluded",
        "reason": "The official product page offers the lens only in L-Mount and Sony E-mount configurations."
      },
      "sources": [
        {
          "url": "https://www.sigma-global.com/en/lenses/a024_50_12/",
          "publisherRelationship": "manufacturer-or-brand",
          "sourceType": "product-page",
          "checked": [
            "identity",
            "mount"
          ],
          "decisionChecks": [
            "release-status"
          ]
        }
      ]
    }
    ```

    `reason`には、どの収録基準を満たさないかが分かる理由を記録します。
    除外した候補製品も調査結果データに残すことで、同じ候補製品を繰り返し調査せずに済みます。

=== "要確認（needs-review）"

    NIKKOR Z CINEMA 50mm T1.9 VVを例に、要確認とした調査結果データを説明します。

    参照元：`research/results/lenses/nikkor/nikkor-z-cinema-50mm-t1-9-vv.json`

    ```json
    {
      "$schema": "../../../../schemas/lenses/research-result.schema.json",
      "id": "nikkor-z-cinema-50mm-t1-9-vv",
      "subject": {
        "manufacturerId": "nikon",
        "brandId": "nikkor",
        "name": "NIKKOR Z CINEMA 50mm T1.9 VV"
      },
      "reviewedOn": "2026-10-19",
      "decision": {
        "status": "needs-review"
      },
      "sources": [
        {
          "url": "https://www.nikon.com/company/news/2026/0908_02/",
          "publisherRelationship": "manufacturer-or-brand",
          "sourceType": "announcement",
          "checked": [
            "identity"
          ],
          "decisionChecks": [
            "release-status"
          ]
        }
      ],
      "unresolved": [
        "Has Nikon issued an official product release announcement or confirmed sale of the NIKKOR Z CINEMA 50mm T1.9 VV?"
      ]
    }
    ```

    `unresolved`には、次の調査で確認する具体的な問いを記録します。
    発売発表または販売確認に加え、Zマウント用製品であることも確認できるまで、収録製品データは作成しません。

`reason`、`notes`、`unresolved`、`sources[].note`の文字列は英語で記述します。

## 共通項目

| 項目 | 記録する情報 |
| --- | --- |
| `$schema` | 調査結果データの検証に使うJSON Schemaへの参照 |
| `id` | 調査結果データを識別するID |
| `subject` | 調査した候補製品のメーカーID、ブランドID、製品名 |
| `reviewedOn` | 判断と情報源の最終確認日 |
| `decision` | 収録、除外、要確認のいずれかの判断 |
| `sources` | 判断や製品情報の確認に使ったURL、発行者との関係、ページ種別、そのページで確認した要素 |
| `notes` | 情報源に明記された事実の補足や、質量をgに換算した場合の計算方法 |
| `unresolved` | 収録判断または値の確定に必要な根拠を問う、具体的な質問 |

最終確認日（`reviewedOn`）には、判断と情報源を実際に確認した日を`YYYY-MM-DD`形式で記録します。
`checked`を変更しただけでは、`reviewedOn`を更新しません。
収録製品データの確定値または`checked`の対象を変更する場合は、関係する情報源を再確認し、現在の判断と情報源を実際に確認した日を記録します。
この日付は、`config/versions.json`の`dataVersion`が表す日付より後にはできません。

調査結果データの`notes`には、測定基準や公式に命名されたバリエーションの適用範囲など、情報源に明記された事実を補足します。
[質量をozまたはlbからgに換算した場合](value-rules.md#numbers-and-conditions)に限り、公表された値と単位に加え、換算に使った係数と丸め方も記録します。
値を選んだ理由、情報源の比較、人間による判断、次に確認する問いは`notes`へ記録しません。
次に確認する問いは`unresolved`に記録します。

## 製品ページと画像を確認する {#check-product-sources}

製品の調査・再調査は、次の順で進めます。
特定の項目だけを再調査する場合も、同じ手順で、その項目の根拠になり得る箇所と画像に絞って確認します。
Issueで気づいた点を報告するだけの場合は、事前の調査は不要です。

1. メーカーやブランドの公式製品ページを原語版も含めて開き、製品に関するすべてのタブを確認し、折りたたまれた項目も展開します。マウントなどの選択を切り替えたら、仕様表と画像がそれぞれどの構成を示すかを確かめます。
2. 本文に仕様が揃っていても、最初からページ内とギャラリーの製品画像をすべて確認します。縦長の画像は拡大して上から下まで読み、図表の数値、単位、測定条件、脚注を元の画像で確かめます。
3. 公式の仕様書やマニュアルを確認し、情報や画像が不足していれば、正規代理店の資料や画像を調べます。
4. 販売の有無や仕様など、未確認の項目が残る場合や、必要な画像が見つからない場合は、[調査対象の大手販売店](#record-sources)で同じ製品を探し、製品ページと画像を必ず確認します。

画像が読み込めない場合や必要な角度の写真がない場合は、画像だけで部材がないと断定しません。

### レンズ内手ぶれ補正 {#lens-stabilization}

[採用できる情報源](#record-sources)で対象のZマウント版にレンズ内手ぶれ補正の搭載を確認できた場合は、`lens.stabilization.present`を`true`にします。
公称補正段数だけが不明な場合は、`ratings`を`null`にします。
採用できる情報源に、対象のZマウント版がレンズ内手ぶれ補正を搭載していないと明記されている場合は、`lens.stabilization`に`{ "present": false }`を記録します。

搭載の有無が明記されていない場合も、[製品ページと画像の確認手順](#check-product-sources)を終え、次の両方を満たせば`{ "present": false }`を記録します。

- 対象の製品、世代、マウント、販売構成を特定し、メーカー、ブランドまたは正規代理店の資料でレンズの機能と仕様を確認できた。
- 製品説明、仕様表、公開されているマニュアル、画像のいずれにも、レンズ内手ぶれ補正の搭載を示す情報がない。

販売店の仕様表に記載がないことや、手ぶれ補正スイッチが見当たらないことだけでは非搭載と判定しません。
ボディ内手ぶれ補正への対応だけでは、レンズ内手ぶれ補正の有無は判断できません。
資料が不足している場合、情報の矛盾を解消できない場合、手ぶれ補正の記載はあってもレンズ内かボディ内か判別できない場合は、`lens.stabilization`を`null`とし、確認すべき点を`unresolved`に記録します。
搭載または非搭載の判定に使った情報源の`checked`には`lens.stabilization`を含めます。

### マウントアダプターの電子接点 {#adapter-electronic-contacts}

[採用できる情報源](#record-sources)でレンズ側とカメラ側のどちらかに電子接点を確認できれば、`electronics.electronicContacts`を`true`にします。
電子接点がないと明記されている場合や、両側のマウント面全体を写した画像で接点がないと確認できる場合は`false`にします。

マウントアダプターでは、接点の有無が明記されておらず、両面の写真も揃わない場合に、製品の機能と操作方法から電子接点の非搭載を判定できます。
[製品ページと画像の確認手順](#check-product-sources)を終えて、次の両方を満たせば`false`にします。

- 対象の製品、世代、マウント、販売構成を特定し、採用できる資料でアダプターの機能と操作方法を確認できた。
- 製品説明、仕様表、公開されているマニュアル、画像のいずれにも、電子接点の存在や接点を使う機能を示す情報がない。

接点を使う機能には、アダプターを介したAF、絞り制御、Exif情報の伝達、フォーカスエイド、給電、カメラ経由のファームウェア更新などがあります。
「手動式」という説明や、販売店の仕様表に接点の記載がないことだけでは判断できません。
資料が不足している場合や、接点の有無をめぐる矛盾が解消しない場合は`null`とし、確認すべき点を`unresolved`に記録します。

判定の根拠にした情報源の`checked`には`electronics`を含めます。
`electronicContacts`を`false`にした場合は、[関連する電子機能の記録規則](reference/schemas/adapters/adapter-components.md#electronics)に従います。

## 情報源を記録する {#record-sources}

収録判断と製品情報の確認には、メーカーまたはブランドの情報源を優先します。

優先する情報源
: 対象製品の公式製品ページ、仕様書、マニュアル、発売発表です。

代替根拠として使う情報源
: 公式製品ページが残っていない場合は、メーカーまたはブランドが運営するクラウドファンディングのページを根拠にできます。
  企業のIR資料やプレスリリースも利用できます。
  正規代理店の製品ページや発表ページも代替根拠に含まれます。
  対象ブランドの正規代理店と確認できた企業は、直販を兼ねていても`authorized-distributor`として扱います。販売の許可だけでは代理店と判断しません。

補完根拠として使う情報源
: メーカーやブランド、正規代理店の資料で確認できない項目に限り、調査対象の大手販売店が明記した製品情報や、掲載画像から直接確認できる事実を採用できます。
  機種、世代、マウント、販売構成が対象製品と一致することを確認します。メーカーの型番が分かる場合は、型番も照合します。
  型番が公表されていなくても、同じ製品と構成を特定できれば、販売店の記載や画像を使えます。
  収録製品データに採用した項目は`checked`に記録します。
  記載の省略を「機能なし」の根拠にせず、情報が矛盾する場合は自動的に選ばず、相違点を確認します。
  販売店のページを`officialProductPages`へ登録することはできません。

販売店の`publisherRelationship`には`retailer`を使います。
調査対象の大手販売店はB&Hのみです。製品ページと画像のURLは、それぞれのホスト名を検証器の該当するリストと照合します。
製品ページには`MAJOR_RETAILER_HOSTS`（`bhphotovideo.com`、`www.bhphotovideo.com`）を使います。
画像（`sourceType: image`）には、上記の2つに`static.bhphoto.com`を加えた`MAJOR_RETAILER_IMAGE_HOSTS`を使います。
大手販売店を追加するには、運営主体が明確で、専門的な製品情報を継続して提供していることを確認し、登録するホスト名とこの記載を更新します。
モールの出品者や自動集約サイトは調査対象の大手販売店に含めません。メーカーやブランドがモールに出品している場合は、[直営店の確認方法](#manufacturer-marketplace-listings)に従います。
検証器は情報源の種類と項目の対応を検査します。どの項目に補完が必要か、どの情報源を優先するか、情報に矛盾がないかは調査時に確認します。

大手販売店のページで販売を確認する場合
: 公式情報と正規代理店の資料で販売を確認できない場合は、調査対象の大手販売店の製品ページ本文を確認します。
  対象のZマウント構成が実際に販売されたこと、または入手可能になったことが明記されていれば、そのページだけで販売確認の根拠になります。
  予約受付、発売予定、製品画像だけでは販売を確認したことになりません。
  販売を確認でき、ほかの[収録条件](overview.md#inclusion-criteria)も満たせば`included`とします。
  販売確認はその情報源の`decisionChecks`に`availability`として記録します。公式の発売発表日（`lifecycle.announcementDate`）に販売日を代用しません。

B&Hのレビュー欄にある購入確認済みの表示
: 公式情報と正規代理店の資料で販売を確認できない場合は、B&Hが対象のZマウント構成の購入を確認済みと表示していれば、過去の販売実績の根拠にできます。
  別マウントの購入や、複数の構成でレビューを共有していて購入した構成を特定できない場合は対象外です。
  投稿者の記述、評価点、レビュー件数は販売実績の根拠にしません。購入確認済みの表示から発売日や現在の販売状況は判断できません。
  表示のあるページを`publisherRelationship: retailer`、`sourceType: retailer-listing`として記録し、`decisionChecks`に`availability`を含めます。

外観画像から確認する情報
: 調査対象の大手販売店の画像は、製品と構成を特定でき、確認したい箇所が明瞭に写っている場合に使えます。
  製品上の表示、マウント、電子接点、操作部、外部機構、外部インターフェース、三脚支持など、外観から直接確認できる事実だけを記録します。
  画像そのもののURLを`sourceType: image`として記録し、製品や構成の特定に使った販売ページも別の情報源として残します。
  動作や状態変化に依存する事実は、複数の状態を写した画像または動画で確認します。
  外観から内部構造、材質、寸法、重量、電子機能、耐候性能、互換性、発売状況を推測しません。
  [マウントアダプターの電子接点](#adapter-electronic-contacts)には専用の判定基準があります。

画像で外周の部材を確認する場合は、少なくとも上・下・左・右の4方向を確認します。同じ側を写した写真が4枚あっても、4方向を確認したことにはなりません。
前面、マウント面、カバーの内側なども、判断対象に応じて確認します。確認できない方向や死角が残る場合は、外周全体を確認済みとはせず、画像だけで部材がないと断定しません。
明瞭に写っている部材の存在は、他の方向を確認できなくても、その範囲に限って記録できます。

形状、溝、目盛りだけでは、部材の可動性、着脱性、用途を確定しません。部材の存在、動作、機能、同梱の有無は別々に確認します。
操作部の分類には、公式または採用可能な補完情報源の操作説明や取扱説明書、または動作と機能を確認できる採用可能な画像・動画などの根拠が必要です。
リングが回転することだけでは、絞りリングやフォーカスリングとは判断できません。機能が不明な部材を装飾とも断定しません。

追加調査の手掛かり
: 調査対象外の販売店、レビュー本文、ニュース、掲示板は、追加調査の手掛かりとして扱います。
  手掛かりを`sources`に残す場合、`checked`と`decisionChecks`はそのページで調べた項目を示します。
  収録判断や製品情報の根拠には、採用できる情報源で確認した事実だけを使います。

### メーカーやブランドによるモールへの出品 {#manufacturer-marketplace-listings}

メーカーやブランドがモールの店舗を直接運営していると確認できた場合は、その出品者が掲載した製品情報や画像をメーカーやブランドの資料として採用できます。
出品者の法人名や事業者情報を、メーカーやブランドの公式情報、公的な法人情報などと照合します。
店舗名、ブランドロゴ、公式ストアという自己申告だけでは直営と判断しません。
複数の出品者が同じページで販売している場合は、製品説明や画像の掲載元も確認します。

出品ページと運営主体の確認に使った情報源を`sources`に記録します。
たとえば、事業者情報から対象製品のメーカーを確認した場合は、その情報源の`checked`に`identity`を含めます。
運営主体の照合に必要な法人名などを構造化された項目で表せない場合は、`sources[].note`に補足します。
出品ページには`publisherRelationship: manufacturer-or-brand`と`sourceType: retailer-listing`を使います。
その出品者が掲載した画像を個別に採用する場合は、同じ`publisherRelationship`で`sourceType: image`とし、画像のURLを記録します。
直営店でも出品ページを`officialProductPages`に含めません。該当する公式製品ページがなければ`officialProductPages`は空配列にします。

### 情報源のURLと確認項目 {#source-urls-and-checks}

`sources[].url`には追跡用パラメーターやページ内の位置を示すフラグメントを除いたURLを記録し、同じ調査結果の`sources`内でURLを重複させません。
判断や収録値の根拠として使った情報源は、別の情報源と同じ要素を扱っている場合や、掲載内容が異なる場合も削除しません。

レンズとマウントアダプターの情報源では、`publisherRelationship`に発行者とメーカー・ブランドとの関係、`sourceType`にページ種別、`checked`にそのページで確認した収録製品データの項目を記録します。
複数の調査結果で同じURLを使う場合は、レンズとマウントアダプターの両データセットを通じて、次の規則を適用します。

- `sourceType`はすべての製品で統一します。
- `publisherRelationship`は同じブランド内で統一します。ブランドが未特定の製品は`unattributed`として一つにまとめて扱います。
- ブランドが異なる場合は、発行者と各ブランドの関係に応じて`publisherRelationship`を変えられます。たとえば、同じカタログの発行者が自社ブランドのメーカーと他社ブランドの正規代理店を兼ねる場合があります。
- `checked`と`decisionChecks`には、製品ごとにそのページで実際に確認した項目を記録します。

各情報源には`checked`と`decisionChecks`の少なくとも一方を記録します。両方を記録する場合も、各配列に重複のない値が1件以上必要です。空配列は使わず、該当しない項目は省略します。
`checked`は`lens.focus`、`mountConfigurations`、`electronics`、`physical.dimensionMeasurements`のように、製品用JSON Schemaのフィールドへ対応する中粒度のパスを使用します。
JSON Schemaに親と子のパスが別々に定義されている場合は、実際に確認した格納先と同じパスを記録します。
たとえば、`physical`は`physical.weightMeasurements`を、`mount`は`mount.electronicContacts`を確認した記録の代わりにはなりません。
収録製品データに確認済みの値がある主要フィールド群は、採用できる情報源のうち少なくとも一つの`checked`で追跡できなければなりません。
`false`と空配列も確認済みの値として追跡し、`null`は未確定なので追跡対象にしません。
収録製品データの`officialProductPages`に残すURLごとに、調査結果データの`sources`に同じURLを記録し、その`checked`に`officialProductPages`を含めます。
公式製品ページが残っていない場合は、`officialProductPages`を空配列にします。この場合、`checked`に`officialProductPages`を追加する必要はありません。
収録製品データに対応するフィールドがない発売状況、販売確認、ライセンス、収録基準は`decisionChecks`へ分けます。
判断の再確認に必要なその情報源についての事実を構造化された項目で表せない場合だけ、`sources[].note`を使用します。

寸法、重量、日付、識別子などの値は収録製品データに記録し、`checked`や`sources[].note`へ重複させません。
`checked`では、個々の数値まで細分化せず、`lens.stabilization`、`electronics`、`physical.weightMeasurements`、`controls`など、収録製品データの格納先を追跡できる単位を選びます。
他の情報源との比較、誤記の断定、値を選んだ理由、調査手順は`sources`へ記録しません。

公式製品ページが削除されたことだけを理由に、製品が販売終了したとは判断しません。

収録製品データの`officialProductPages`と、調査結果データの`sources`の違いは[値の読み方](value-rules.md#urls)で説明しています。

!!! warning "調査過程のログは保存しません"

    AIとの会話、プロンプト、モデル名、一括調査の作業管理記録、重複した取得ログ、推測による結論は調査結果データへ記録しません。
    判断を再確認するために必要な結論、情報源、未解決事項だけを残します。

## 収録条件や仕様を確認できない場合 {#unknown-required-specs}

製品の同一性、発売状況、Zマウント用の構成など、収録判断に必要な根拠が不足している場合は`needs-review`とします。
収録条件を満たしている場合は、個別の仕様が不明という理由だけで`needs-review`や`excluded`に変更しません。

- **不明な値を表せる場合**は、`included`とし、スキーマが許す範囲で`null`や項目の省略などの[値の規則](value-rules.md#value-states)を適用します。調査結果データの`unresolved`には、必要な根拠を中立的な質問として記録します。
- **必須の仕様が不明で、スキーマでその状態を表せない場合**は、その製品だけ登録・更新を保留します。調査結果データと収録製品データの片方だけを作成したり、仮の値を入れたりしません。既存の両ファイルは`reviewedOn`も含めて変更せず、他の製品の作業を続けます。

たとえば、[単体で販売されるテレコンバーター](reference/schemas/lenses/product-type-teleconverter.md)のAF対応（`teleconverter.supportsAutofocus`）は不明なら`null`にできます。
一方、倍率（`teleconverter.magnification`）には正の数、装着時に暗くなる段数（`teleconverter.apertureLossStops`）には0以上の数が必要です。どちらかを確認できなければ登録・更新を保留します。

保留した場合は、製品名、対象の項目パス、確認した情報源、不足している根拠、具体的な質問を報告し、人に判断を求めます。
確認後も採用できる根拠が得られなければ、保留を続けます。

## ファイル配置とJSON Schema

レンズと関連光学製品のデータセットと、マウントアダプターのデータセットでは、調査結果データの構造とJSON Schemaを分けています。
各候補製品の調査結果データは、対応するデータセットのディレクトリに1ファイルずつ置きます。

| データセット | ファイル配置 | JSON Schemaリファレンス |
| --- | --- | --- |
| レンズと関連光学製品のデータセット | `research/results/lenses/<brand-directory>/<result-id>.json` | [lenses/research-result](reference/schemas/lenses/research-result.md) |
| マウントアダプターのデータセット | `research/results/adapters/<brand-directory>/<result-id>.json` | [adapters/research-result](reference/schemas/adapters/research-result.md) |

`<brand-directory>`には、メーカーとブランドのレジストリで定義されたブランドIDを使います。
ブランドをまだ確認できない候補製品は、`unattributed/`に置きます。

収録と判断した場合は、調査結果データの`id`と`decision.recordId`を、対応する収録製品データの`id`と一致させます。
調査結果データに記録したメーカーID、ブランドID、製品名も、対応する収録製品データと一致させます。
対応する収録製品データの`lifecycle.announcementDate`と`lifecycle.officialDesignations[].observedOn`は、調査結果データの`reviewedOn`より後の日付にはできません。
除外と要確認の調査結果データは、対応する収録製品データを持ちません。

## 関連ページ

- [製品情報の報告と編集](contribute.md)：Issueでの報告と直接編集の手順
- [収録範囲と考え方](overview.md)：収録、除外、要確認を判断する基準
- [データモデル](data-model.md)：調査結果データ、収録製品データ、配布データの関係
- [用語集](glossary.md)：収録判断と情報源に関する用語
- [JSON Schemaリファレンス](reference/schemas/index.md)：型、必須項目、条件付き制約
