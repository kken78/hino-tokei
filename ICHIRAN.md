# いまある統計の一覧

`tools/ichiran.py` が表から作る。手で直さない。

| 取り込みの手順 | 統計 | 発行者 | 項目（うち決定） | 数値の表の行（数値がある） | 計算した数値の表の行 | 地域 | 年の範囲 | もとの資料 | 読み直しの行 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| kaigo-jokyo | 介護保険事業状況報告 月報（暫定版） | 厚生労働省 | 5（0） | 230（230） | 138 | 全国、日野町、滋賀県 | 2015〜2026 | 115 | 299 |
| kokusei | 国勢調査（人口の総数、年齢3区分） | 総務省統計局 | 13（7） | 204（195） | 0 | 日野町、全国、滋賀県 | 1920〜2025 | 9 | 332 |
| shichomin-keizai | 滋賀県市町民経済計算（市町内総生産、市町民所得） | 滋賀県（総合企画部 統計課） | 7（0） | 159（157） | 0 | 滋賀県、日野町 | 2011〜2023 | 7 | 159 |
| furusato | ふるさと納税に関する現況調査結果（団体別の表） | 総務省 | 9（0） | 360（360） | 0 | 日野町、全国、滋賀県（県分）、滋賀県（県内市町の集計）、滋賀県（市町村合計）、滋賀県（合計） | 2008〜2026 | 22 | 360 |
| noka | 農林業センサス（総農家数・販売農家数・自給的農家数、農業経営体数、経営耕地面積） | 農林水産省 | 9（0） | 126（114） | 0 | 日野町、滋賀県、全国 | 2005〜2025 | 32 | 126 |
| kome | 米の生産（作物統計調査の水稲：収穫量累年統計・市町村別データ・令和8年産の予想収穫量と収穫量（速報））と価格（米の相対取引価格の年産別平均価格） | 農林水産省 | 20（0） | 724（711） | 0 | 滋賀県、全国、日野町 | 1958〜2026 | 49 | 724 |
| jinko-dotai | 人口動態統計（出生数・死亡数・合計特殊出生率） | 厚生労働省 | 8（0） | 545（497） | 0 | 全国、滋賀県、日野町 | 1899〜2025 | 31 | 545 |

## 項目

| 項目 | 名前 | 単位 | 取り込みの手順 | 決定 |
| --- | --- | --- | --- | --- |
| hihokensha-1go | 第１号被保険者数 | 人 | kaigo-jokyo | 案 |
| ninteisha-1go | 要介護（要支援）認定者数（第１号被保険者） | 人 | kaigo-jokyo | 案 |
| ninteiritsu-1go | 第１号被保険者に対する65歳以上の認定者数の割合 | ％ | kaigo-jokyo | 案 |
| ninteisha-sosu | 要介護（要支援）認定者数（総数） | 人 | kaigo-jokyo | 案 |
| ninteiritsu-sosu | 第１号被保険者数に対する認定者の総数の割合 | ％ | kaigo-jokyo | 案 |
| jinko-kokusei | 国勢調査の人口（総数） | 人 | kokusei | 2026-12-13 |
| jinko-kokusei-15miman | 国勢調査の15歳未満人口（原数値） | 人 | kokusei | 2026-12-13 |
| jinko-kokusei-15-64 | 国勢調査の15～64歳人口（原数値） | 人 | kokusei | 2026-12-13 |
| jinko-kokusei-65ijo | 国勢調査の65歳以上人口（原数値） | 人 | kokusei | 2026-12-13 |
| jinko-kokusei-15miman-hokan | 国勢調査の15歳未満人口（不詳補完値） | 人 | kokusei | 2026-12-13 |
| jinko-kokusei-15-64-hokan | 国勢調査の15～64歳人口（不詳補完値） | 人 | kokusei | 2026-12-13 |
| jinko-kokusei-65ijo-hokan | 国勢調査の65歳以上人口（不詳補完値） | 人 | kokusei | 2026-12-13 |
| jinko-kokusei-15miman-wariai | 国勢調査の15歳未満人口の割合（原数値） | ％ | kokusei | 案 |
| jinko-kokusei-15-64-wariai | 国勢調査の15～64歳人口の割合（原数値） | ％ | kokusei | 案 |
| jinko-kokusei-65ijo-wariai | 国勢調査の65歳以上人口の割合（原数値） | ％ | kokusei | 案 |
| jinko-kokusei-15miman-wariai-hokan | 国勢調査の15歳未満人口の割合（不詳補完値） | ％ | kokusei | 案 |
| jinko-kokusei-15-64-wariai-hokan | 国勢調査の15～64歳人口の割合（不詳補完値） | ％ | kokusei | 案 |
| jinko-kokusei-65ijo-wariai-hokan | 国勢調査の65歳以上人口の割合（不詳補完値） | ％ | kokusei | 案 |
| sou-seisan | 市町内総生産（名目） | 百万円 | shichomin-keizai | 案 |
| sou-seisan-1ji | 市町内総生産のうち第一次産業 | 百万円 | shichomin-keizai | 案 |
| sou-seisan-2ji | 市町内総生産のうち第二次産業 | 百万円 | shichomin-keizai | 案 |
| sou-seisan-3ji | 市町内総生産のうち第三次産業 | 百万円 | shichomin-keizai | 案 |
| sou-seisan-seizo | 市町内総生産のうち製造業 | 百万円 | shichomin-keizai | 案 |
| shichomin-shotoku | 市町民所得（要素費用表示） | 百万円 | shichomin-keizai | 案 |
| shichomin-shotoku-hitori | 1人当たり市町民所得 | 千円 | shichomin-keizai | 案 |
| furusato-ukeire-gaku | ふるさと納税の受入額（現況調査） | 千円 | furusato | 案 |
| furusato-ukeire-kensu | ふるさと納税の受入件数（現況調査） | 件 | furusato | 案 |
| furusato-hiyo-gokei | ふるさと納税の募集に要した費用の合計（現況調査） | 円 | furusato | 案 |
| furusato-hiyo-chotatsu | 返礼品（等）の調達に係る費用（現況調査） | 円 | furusato | 案 |
| furusato-hiyo-wariai | 受入額に占める費用の割合の合計（現況調査） |  | furusato | 案 |
| furusato-kojo-shichoson | ふるさと納税に係る寄附金税額控除額（市町村民税） | 円 | furusato | 案 |
| furusato-kojo-dofuken | ふるさと納税に係る寄附金税額控除額（道府県民税） | 円 | furusato | 案 |
| furusato-kojo-ninzu | ふるさと納税に係る寄附金税額控除の人数（市町村民税の欄） | 人 | furusato | 案 |
| furusato-kojo-kifukin | ふるさと納税に係る寄附金額（住民が寄附した額。市町村民税の欄） | 円 | furusato | 案 |
| noka-sonoka | 総農家数 | 戸 | noka | 案 |
| noka-hanbai | 販売農家数 | 戸 | noka | 案 |
| noka-jikyu | 自給的農家数 | 戸 | noka | 案 |
| noka-keieitai | 農業経営体数 | 経営体 | noka | 案 |
| noka-keieitai-kojin | 農業経営体のうち法人化していない個人経営体の数 | 経営体 | noka | 案 |
| noka-keieitai-dantai | 団体経営体数 | 経営体 | noka | 案 |
| noka-kochi-sonoka | 総農家の経営耕地面積 | ha | noka | 案 |
| noka-kochi-hanbai | 販売農家の経営耕地面積 | ha | noka | 案 |
| noka-kochi-keieitai | 農業経営体の経営耕地面積 | ha | noka | 案 |
| kome-sakuzuke | 水稲の作付面積（子実用） | ha | kome | 案 |
| kome-sakuzuke-shushoku | 水稲の主食用作付面積 | ha | kome | 案 |
| kome-tanshu | 水稲の10a当たり収量（ふるい目幅1.70mm） | kg | kome | 案 |
| kome-shukaku | 水稲の収穫量（子実用） | t | kome | 案 |
| kome-shukaku-shushoku | 水稲の収穫量（主食用（生産者ふるい下米含む）） | t | kome | 案 |
| kome-sakkyo | 水稲の作況指数（収穫期。生産者ふるい目幅ベース） |  | kome | 案 |
| kome-sakkyo-170 | 水稲の作況指数（収穫期。1.70mmベース） |  | kome | 案 |
| kome-sakuzuke-sokuho | 水稲の作付面積（子実用）（速報） | ha | kome | 案 |
| kome-sakuzuke-shushoku-sokuho | 水稲の作付面積（主食用）（速報） | ha | kome | 案 |
| kome-tanshu-sokuho | 水稲の10ａ当たり収量（ふるい目幅1.70mm）（速報） | kg | kome | 案 |
| kome-shukaku-sokuho | 水稲の収穫量（子実用）（速報） | t | kome | 案 |
| kome-shukaku-shushoku-sokuho | 水稲の収穫量（主食用（生産者ふるい下米含む））（速報） | t | kome | 案 |
| kome-tanshu-yoso | 水稲の10ａ当たり予想収量（ふるい目幅1.70mm） | kg | kome | 案 |
| kome-shukaku-shushoku-yoso | 水稲の予想収穫量（主食用（生産者ふるい下米含む）） | t | kome | 案 |
| kome-shukaku-yoso | 水稲の予想収穫量（子実用） | t | kome | 案 |
| kome-kakaku-zen | 米の相対取引価格 全銘柄平均（年産の通年平均） | 円／玄米60kg | kome | 案 |
| kome-kakaku-shiga-koshihikari | 米の相対取引価格 滋賀 コシヒカリ（年産の通年平均） | 円／玄米60kg | kome | 案 |
| kome-kakaku-shiga-mizukagami | 米の相対取引価格 滋賀 みずかがみ（年産の通年平均） | 円／玄米60kg | kome | 案 |
| kome-kakaku-shiga-kinuhikari | 米の相対取引価格 滋賀 キヌヒカリ（年産の通年平均） | 円／玄米60kg | kome | 案 |
| kome-kakaku-shiga-nihonbare | 米の相対取引価格 滋賀 日本晴（年産の通年平均） | 円／玄米60kg | kome | 案 |
| shussei-dotai | 人口動態統計の出生数（確定数、暦年） | 人 | jinko-dotai | 案 |
| shussei-dotai-gaisu | 人口動態統計の出生数（月報年計（概数）、暦年） | 人 | jinko-dotai | 案 |
| tokushu-shussei-dotai | 合計特殊出生率（人口動態統計・確定数、年ごと） |  | jinko-dotai | 案 |
| tokushu-shussei-dotai-gaisu | 合計特殊出生率（月報年計（概数）、年ごと） |  | jinko-dotai | 案 |
| tokushu-shussei-bayes | 合計特殊出生率（人口動態保健所・市区町村別統計、5年間、ベイズ推定値） |  | jinko-dotai | 案 |
| tokushu-shussei-5nen | 合計特殊出生率（人口動態保健所・市区町村別統計、5年間、ベイズ推定でない値） |  | jinko-dotai | 案 |
| shibo-dotai | 人口動態統計の死亡数（確定数、暦年） | 人 | jinko-dotai | 案 |
| shibo-dotai-gaisu | 人口動態統計の死亡数（月報年計（概数）、暦年） | 人 | jinko-dotai | 案 |
