# データのライセンス

このリポジトリには、作者が書いたもの、作者が整理したもの、国などの発行者の資料から写したものが含まれており、それぞれ扱いが異なります。

| 対象 | 該当するもの | 扱い |
|---|---|---|
| プログラム | tools/、.github/workflows/ | GNU Affero General Public License v3.0 以降（AGPL-3.0-or-later、LICENSE） |
| データの構造 | teigi/、data/、kakunin/ の表の列の作り方、id、種類・状態・版の付け方、資料の中の場所の指し方、注、作者が書いた項目の定義の文（何を数えたものか、時点の決め方）、取得した日・sha256 などの記録、ツールが割った値とその式。SCHEMA.md に定めた表の形と決まり | CC BY 4.0 |
| もとの資料から写した部分 | 表の中の、資料の名前、資料の表の見出しの字、資料の文言（inyo の列などに写したもの）、資料の値 | このリポジトリのライセンスの対象外 |

もとの資料から写した部分は、各資料の発行者のものです。利用するときは、出典の台帳（data/shutten/）の joken の列にある各発行者の利用条件によってください。いま入っている資料の利用条件は、次のとおりです（2026-12-13 に確認）。

- 厚生労働省ホームページ：公共データ利用規約（第1.0版）に準拠（https://www.mhlw.go.jp/chosakuken/index.html）
- 政府統計の総合窓口（e-Stat）：e-Stat の利用規約（https://www.e-stat.go.jp/terms-of-use）

このリポジトリの値の表は、発行者の資料を加工して作成したもので、発行者が作成したものではありません。ツールが資料から取り出した値と、生成AIがページの画像から読んだ値を含み、誤りや欠けがあることがあります。内容は、もとの資料で確認してください。もとの資料の URL は data/shutten/ にあります。

データの構造を利用する場合は、「hino-tokei（https://github.com/kken78/hino-tokei）をもとに作成」のように出典を表示し、CC BY 4.0 であることを示してください。改変した場合は、その旨もあわせて書いてください。

## 入力のリポジトリ

照合のために、次のリポジトリのデータを読むだけで使います。それぞれのライセンスは、各リポジトリの定めによります。

- shiga-hino-plans（計画）
- hino-town-docs、hino-context、hino-dashboard、hino-zaisei、hino-senryaku-kensho、hino-population、hino-shisan、choisoko-hino-dashboard（`teigi/sashi.tsv` が場所を指す先。表の ji と doko の列には、これらのリポジトリのファイルの中の字を写している）
