# AGENTS.md — taiiku（体育の動きの教材）

体育で「体の動かし方」を説明する教材を置く。どのAIも作業前にここを読む。
利用者のプロファイル・共通の理念は `sankisuguya-create/-` の `AGENTS.md` が正本。

## 説明のスケールと表現（設計の前提）

動きの説明は、対象の大きさで適した表現が違う。

| スケール | 例 | 表現 | 置き場 |
|---|---|---|---|
| 個人の体勢・運動 | 側転、チェストパス、走り方 | 関節が見える人形（3D、2D影絵） | `app/`（学習BASE の体育のページ） |
| ボール運動・少人数の位置関係 | パスの回し方、守り方 | 3Dの角柱など簡単な形 | （未作成）`plays/` |
| 学年規模の動き | 入場、隊形移動 | 点の集まり | （未作成。`flow-line-guide` との関係を先に決める） |

## 読む順序

1. `docs/methodology/contact-driven-motion.md` — **動作を作る・直す時は必ず読む**（接点駆動法）
2. `docs/mannequin.md` — 人形の仕様（寸法・色・関節）
3. `app/src/<名前>.notes.md` — その動作の手本の読み取り記録

## 置き場

```
server/Taiiku.js            学習BASE（learning-base）が取りこむサーバー。ページを返す（手順は app/README.md）
app/src/<名前>.html         動きのページの元（直すのはこれ）
app/pages/<名前>.html       動きのページ（tools/build.py が lib/ を埋め込んで作る生成物。直接直さない）
app/src/<名前>.notes.md     手本の出典・読み取った時刻表・こつ・推定した部分・未確認
docs/methodology/           作り方の正本
docs/mannequin.md           人形の仕様
docs/child-model.md         子どもの人形の仕様・出典・利用条件・測定
lib/mannequin.js            人形の組み立て（見た目の切り替え・関節）
lib/child.js                子どもの人形の組み立て（mannequin.js と同じ使い方）
lib/childcrew.js            大なわ用。同じ子どもの人形を、形を使い回して大勢出す
lib/childclip.js            力学から解いた動きを人形に着せる（データは models/child9/clips/。tools/child/clips.py で作る）
models/child9/              子どもの人形のデータ（tools/child/ で作る生成物）
prototypes/                 過去の試作（参照用。改修しない）。prototypes/joints/ は関節の確認ページ（src.html から組み立て）
tools/verify/               検証の道具（接点・加速度・可動域・干渉・腕の伸び）。coach.js は利用者の指摘を検査にしたもの
```

- **手本動画そのものは置かない**（著作権。動画から読んだ時刻・形だけを `notes.md` に書く）。
- 個人情報・児童の映像は置かない。
- 動きのページは1ファイル（three.js r128 を jsDelivr から読む以外は外部に依存しない）。学習BASE が apps.lock.json のコミットで取りこんで配る（taiiku の main にマージすると版を上げる PR が自動でできる）。

## 共通部分

- 人形の組み立ては `lib/mannequin.js` に切り出した（2026-11-20。見た目の切り替えを全ページで同じにするため）。
- 逆運動学・ならし・接点・再生画面は、まだ各ページに複製している。3つ目の動作を作る時に `lib/` へ切り出す。
- 直したら `python3 tools/build.py` で配るページを組み立て直し、`tools/verify/check.js` で検証する。

## 検証

`tools/verify/check.js <ページ>`（Playwright）。ページは `window.__motion` を公開する（各ページの末尾）。
この作業環境では cdnjs に届かないため、three.js r128 を `npm pack three@0.128.0` で取得して差し替える（スクリプト内の説明）。

## 利用者の指摘は検査に残す
- 動きを直してと言われ、その指摘が数値で測れる時（「ひざを伸ばす」「床につけない」「右腕が上」など）は、直した後に `tools/verify/coach.js` の `CHECKS` に1行足す（由来に日付と言葉）。
- 動きを直したら、毎回 `node tools/verify/coach.js <three.min.jsのパス>` を通してから渡す。崩れた項目があれば、前の指摘が後戻りしている。
- 測れない指摘（「不自然」「キビキビしすぎ」）は足さない。数値に言い換えられる時だけ足す。

## AIの役割分担

このプロジェクトでは、分析・設計と実働を次のように分ける。

| 担当 | 受け持つ作業 | 主な出力先 |
|---|---|---|
| **Antigravity（分析・計画）** | YouTube等の手本動画や文献からの動作分析（時刻表・局面分解・こつ・よくある失敗との対比・実測値との照合）と、改修計画・仕様・検証基準の設計 | `app/src/<名前>.notes.md`、`docs/`（例：`docs/child-vault-jumprope-plan.md`） |
| **Claude（実働・検証）** | 分析資料と計画に基づくコード実装（`app/src/`・`lib/`・`tools/child/` 等）、力学ソルバー（`tools/child/solve.py`）や組み立て（`tools/build.py`・`tools/child/bake.js`）の実行、数値・画面検証（`tools/child/physics.py`・`tools/verify/check.js`・`tools/verify/coach.js`）、コミットとPR作成 | ソースコード・検証結果・作業ブランチ |

### 引き継ぎの約束
- 手本動画そのものはリポジトリに置かない。Antigravity は読み取った時刻・角度・接点条件・よくある失敗・合格基準（`over()`・床で出せない力・すき間・`coach.js` に足す項目）を文書に残して Claude に渡す。
- リモート環境で YouTube の再生制限（ボット確認など）に当たる場合は無理に回避せず、公開指導資料・字幕／書き起こし・バイオメカニクス文献・利用者が共有した読み取り記録を根拠にし、確認できていない箇所は「未確認」と明記する。
- `main` へマージすると `learning-base` への配布 PR が自動で作られるため、子どもの人形や試作の作業は専用ブランチ（例：`claude/eager-edison-h86om0` 系）で進め、利用者の確認なしに `main` へ push・マージしない。

