# Net de Tennis — glossary and style

## Policy (decided by Claude under the user's blanket approval; see docs/decisions.md)
- Honorifics dropped (さん after a handle → nothing / omitted; ちゃん in "メロディーちゃん" → "Melody").
- Names in Western order; romanization below is the project standard.
- Register: light, upbeat arcade-sports UI. System messages: short, clear, imperative ("Press the A Button.").
- Text is drawn with a fixed-width font: every ASCII char = 1 cell, every full-width char = 2 cells.
  The `width` column is the original display width in cells; stay at or under it (lint hard cap = width, +2 for widths over 8).
- Plain ASCII only. Allowed full-width glyphs (special meaning in-game): ＃ (inserted name), ＄ (heart),
  ＜ (angry mark), ＞ (sweat/sad mark), ＾ (happy mark), ・ (Yes/No separator, required in every はい・いいえ), ♪ ☆. (～ is written as ASCII ~.)
- Keep printf placeholders (%d, %4d, %s ...) exactly, in the same order.
- Fragments: many lines are pieces of one sentence drawn on consecutive rows or around a value
  (a port name, a number, a handle). Translate each piece so the assembled lines read naturally; neighbouring ids are the other pieces.
- Leading full-width spaces in JP usually leave room for a digit or name drawn over the text: keep an equal-width gap of ASCII spaces (one full-width space = 2 spaces).
- Yes/No prompts: "はい・いいえ" → "Yes・  No  " exactly (the highlight bar needs it).

## Terms
| JP | EN | notes |
|---|---|---|
| 通信対戦 | Network Battle | the online mode; "online match" in running text ok |
| 対戦 | match / battle | |
| 対戦ルーム | Battle Room | |
| 対戦ジャンル | Battle Genre | |
| 入室 | enter (a room) | |
| カプコンＩＤ | Capcom ID | |
| ＮＥＴファイル | NET File | the shared network settings file on the memory card |
| ハンドルネーム / ハンドル名 | Handle | |
| ドリームパスポート | Dream Passport | |
| サーバー | server | |
| 回線 | line (phone line) / connection | |
| ＫＤＤ回線 | KDD line | KDD = telecom carrier, keep |
| セガプロバイダー | Sega Provider | |
| 課金情報 | Billing Info | |
| 料金上限 | Fee Limit | |
| ダイヤルＱ２ | Dial Q2 | |
| メモリーカード | memory card | |
| ポートＡ－１ | Port A-1 | ports: A-1 .. D-2 |
| コントロールポート | control port | |
| エキシビジョン | Exhibition | |
| オリジナルキャラ | Original Character | "Orig. Char." only if width forces |
| ゲームオプション | Game Options | |
| セーブ・ロード | Save/Load | |
| ネットワーク | Network | |
| 吹き出し | speech balloon / balloon | |
| 吹き出し顔 | balloon faces | |
| 隠しカラー | hidden colors | |
| ラケットタイプ | racket type | |
| メロディーちゃん | Melody | secret character |
| シングルス / ダブルス | Singles / Doubles | |
| 協力ダブルス | Co-op Doubles | two players on one team vs CPU |
| ハンディキャップ | Handicap | |
| ランク / ランキング | Rank / Ranking | |
| 全国ランキング | National Ranking | |
| リプレイ | replay | |
| ～回戦 / 最終戦 | Round N / Final | tournament rounds |
| 初心者 | beginner | |
| 関西弁 | Kansai dialect → in English: "Kansai" voice; render as a folksy, brash slang voice | |
| お嬢様 | Rich Girl | |
| 外国人 | Foreigner | |
| コギャル | Gal (kogal) | trendy teen slang voice |
| 赤ちゃん | Baby | baby talk |
| おじいちゃん / おばあちゃん | Grandpa / Grandma | |
| 男の子 / 女の子 | Boy / Girl | |

## Character names
| JP | EN |
|---|---|
| ヒカル | Hikaru |
| フェンミン | Fengmin |
| ルイス | Luis |
| カンポル | Kampol |
| ジーマ | Zima |
| ランファン | Lanfang |
| エリシア | Elysia |
| ジェーン | Jane |
| エリコフ | Erikov |
| ナタリー | Natalie |
| グラフト | Graft |
| アムリッタ | Amritta |
| マルチネル | Martinel |
| バッジ | Badge |
| キャリー | Carrie |
| メロディー | Melody |

## Player stats (as spelled on the game's own graphics)
POWER, GUTS, FOOTWORK, MIRACLE, CONTROL, VOLLEY, BACKHAND, SPIN
