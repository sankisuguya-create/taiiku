# 体育の動きの教材（学習BASE に載せる）

跳び箱・マット・ボール運動・縄跳びの動きを、関節が見える人形で見せるページ。**学習BASE（learning-base）の体育のページとして配る。** 単独の GAS は作らない。

## 仕組み
- サーバー：`server/Taiiku.js`（作戦ボードと共通）。`…/exec?app=taiiku&page=<ページ>&tech=<技>` で、そのページを返す。`tech` の技で開き、技の切り替えボタンは隠す。
- ページ：`app/pages/<名前>.html`（`app/src/<名前>.html` と `lib/mannequin.js` から `python3 tools/build.py` で組み立てる生成物）。学習BASE では枠だけを返し、中身は端末のブラウザが jsDelivr から版（コミット）で固定して読む（`server/Taiiku.js` の `taiikuShell_`。人形のデータで1枚24〜38万字あり、学習BASE の配布物に入れると約2MBになるため）。作戦ボードだけは `apps.lock.json` の `files` で取りこむ。
- 単元・動き：学習BASE の目録（`catalog/pages.json`）に、動き1つ＝1ページで書く（`unit` が単元、`params` が `{page, tech}`）。
- 表示／非表示：学習BASE の先生の画面の「公開」で、ページ（動き）ごとに切り替える。目録の `defaultOn` が初めの状態。

## 場面と表示の段階（lib/scene.js）
URL（学習BASE が渡す）か、ページの # の後ろで指定する。`tech` 技／`phase` 局面（0から）／`speed` vslow・slow・normal／`view` 見る向きのボタンの名前／`loop=1` その局面をくり返す／`ui` kid（児童用：再生・速さ・局面だけ、ほかは「くわしく」に畳む）・kiosk（置き端末：操作を隠し、局面を大きくくり返す）。
学習BASE の目録の `scenes`（場面の候補）を、先生が「いまの学習」で選ぶ。例：`#tech=daijou&phase=3&speed=vslow&loop=1&ui=kid`

## 学校に届くまで（自動反映）
1. taiiku の main にマージする。
2. 1時間以内に、学習BASE に「教科の版を上げる」PR が自動でできる（検査が通った時だけ）。
3. それをマージすると学校に届く（学習BASE の手順。GAS への貼り直しは学習BASE の決まりに従う）。

ページや目録を足した時は、`server/Taiiku.js` の `TAIIKU_PAGES` と学習BASE の `catalog/pages.json` も直す（自動の版上げは `commit` だけを書き換える）。

## 動き（ページと技）
| 単元 | 動き | page | tech |
|---|---|---|---|
| 跳び箱 | 開脚跳び・かかえ込み跳び・台上前転 | `vault` | `kaikyaku`・`kakaekomi`・`daijou` |
| マット | 体育座り・前転の姿勢・前転・後転 | `roll` | `sit`・`tuck`・`zenten`・`koten` |
| マット | 側方倒立回転 | `cartwheel` | （なし） |
| ボール運動 | チェストパス | `chestpass` | （なし） |
| 縄跳び | 前回し・駆け足跳び・キック跳び・交差跳び・あや跳び・二重跳び・三重跳び | `jumprope` | `mae`・`kake`・`kick`・`kousa`・`aya`・`niju`・`sanju` |

技を足す時は、`server/Taiiku.js` の `TAIIKU_PAGES` の `techs` と、学習BASE の目録の両方に足す。
