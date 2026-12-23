## Summary / 変更内容

<!-- Briefly explain what changed and why. List the checks you ran and their results. / 何を、なぜ変更したかを短く説明し、実行した検証と結果を記載してください。 -->

## Evidence sources / 情報源

<!-- For product data changes, list the evidence URLs and what each source establishes, following the source rules in the research guide. / 製品データの変更では、調査結果データの情報源規則に従い、根拠として使ったURLと各情報源で確認した内容を記載してください。 -->

<!-- For third-party text, images, logos, or similar material, identify the rights holder, source, terms of use, and any portions the permission does not cover. / 第三者の文章、画像、ロゴなどを含める場合は、権利者、出典、利用条件、許諾の対象外となる部分を記載してください。 -->

## Unresolved questions / 未解決事項

<!-- Write `None` if there are no unresolved questions. / 判断を保留した点がなければ「なし」と記載してください。 -->

## Translation source / 文書の翻訳元

<!-- For translation updates, name the primary-edition file or source commit. / 翻訳の更新では、基準版のファイルまたは翻訳元コミットを記載してください。 -->

## Checklist / 確認

- [ ] For product data changes, I edited the necessary research results, canonical records, and registries as applicable / 製品データの変更では、必要な調査結果データ、収録製品データ、レジストリを編集した
- [ ] I did not edit generated files manually / `dist/` と `PRODUCTS.md` を直接編集していない
- [ ] I ran `uv run --locked zproduct-generate` and included any resulting generated-file changes / `uv run --locked zproduct-generate`を実行し、生成結果に差分がある場合は含めた
- [ ] I ran the repository checks with `uv run --locked tools/check.py` / `uv run --locked tools/check.py` を実行した
- [ ] I built both documentation editions with `uv run --locked tools/docs.py` / `uv run --locked tools/docs.py` を実行した
- [ ] For documents with Japanese and English editions, I updated both in this pull request and verified that they convey the same meaning / 日英両版がある文書の変更では、同じPull Requestで両版を更新し、意味が一致することを確認した
- [ ] I did not infer facts that the recorded evidence does not establish / 記録した情報源で確認できない事実を推測していない
- [ ] I am authorized to provide every contribution under the applicable project license ([Licensing](https://katsuraiwamoto.github.io/z-mount-product-database/license/) / [ライセンス](https://katsuraiwamoto.github.io/z-mount-product-database/ja/license/)) / すべての貢献内容を、該当するプロジェクトのライセンスで提供する権限を持っている
- [ ] I did not copy issue attachments submitted as research evidence directly into public documentation / Issueに調査資料として添付された画像などを、そのまま公開文書へ転載していない
