# taiiku

体育の授業で「体の動かし方」を説明するための教材。関節が見える模擬人形で、手本の動きを回して・止めて・ゆっくり見られる。

## アプリ（学習BASE の体育のページ）

体育の教材は、学習BASE（learning-base）の体育のページとして配る（GAS は学習BASE の1つだけ）。作戦ボード（`linepb/`）と動きの教材（`app/`）を、`server/Taiiku.js` が返す。単元・動きは学習BASE の目録に1動き＝1ページで載り、先生は学習BASE の画面の「公開」で表示／非表示を切り替える。taiiku の main にマージすると、学習BASE に版を上げる PR が自動でできる。手順は `app/README.md`。

```
server/Taiiku.js 学習BASE が取りこむサーバー（ページを返す）
app/pages/*.html 動きのページ（生成物）
app/src/*.html   動きのページの元（直すのはこれ）＋ *.notes.md（手本の読み取り記録）
lib/mannequin.js 人形（全ページ共通）
prototypes/compare/ 動きをくらべる（試作）。とった動画とお手本を同じ瞬間で並べる。設計は design.md
linepb/          ラインポートボールの作戦ボード
oonawa/          大なわ 八の字とびのしくみ（国語「話し合い」用の GAS。Parameter-Simulater から移動。手順は oonawa/README.md。貼るのは oonawa/gas/ の3つ）
```

| 単元 | 動き | ページ |
|---|---|---|
| 跳び箱 | 開脚跳び・かかえ込み跳び・台上前転 | `vault` |
| マット | 体育座り・前転／側方倒立回転 | `roll`／`cartwheel` |
| ボール運動 | チェストパス | `chestpass` |
| 縄跳び | 前回し・駆け足跳び・キック跳び・交差跳び・あや跳び・二重跳び | `jumprope`（縄は形を決めて描く） |
| 大なわ | 八の字とびの注意点（試作：入るタイミング・引っかかった後） | `longrope`（学習BASE へは未登録） |

各動きの操作：再生・速さ・局面へとぶ・見る向き・拡大縮小（2本指でも可）。

## 作り方

`docs/methodology/contact-driven-motion.md`（接点駆動法）。AIは `AGENTS.md` から読む。
