# ソフトウェア作業のスロップ: 2025〜2026 年の動向

調査日 2026-12-20。表記: [一次] は一次資料を読んだもの、[二次] は報道や要約のみ、[未確認] は確かめられなかったもの。

## 1. OSS への AI 報告・PR の流入と、その対応

- **curl が bug bounty を終了**（2026-01-26 告知、01-31 終了）[一次 S1]。確認済み脆弱性になる報告の割合が、例年の 15% 超から 2025 年は 5% 未満に落ちた。理由として「AI スロップ、人間の報告の質の低下、助けずに穴を突く態度」の 3 つを挙げ、報奨金をやめて HackerOne から GitHub の非公開報告に移した。2026-04 には「スロップは消え、AI を使った良い報告が増えて手間が増えた」と述べた [二次 S2。本人の SNS 投稿の引用]。
- **Linux カーネル**: Torvalds が 2026-05-17 の 7.1-rc4 告知で、同じツールによる重複報告でセキュリティ ML が「ほぼ管理不能」と述べた [二次 S3]。security-bugs 文書には「AI を使ったバグ探しの責任ある使い方」の節がある [一次 S4]。AI 製の報告の欠陥として、長すぎること、Markdown の装飾、脅威モデルを外れた理論上の影響の列挙の 3 つを挙げ、動く再現手順を求める。AI で見つけたバグは他の人も同時に見つけるので公開扱いにせよ、とも書く。
- **Linux Foundation 調査**（2026-10-20）[一次 S5]: 受け取る PR の 25% がスロップと推定された。これは件数を数えた値ではなく、回答者の見積もりである。正式な AI 方針を持つプロジェクトは 35%、方針も予定もないのは 32%。
- **方針の実態**（arXiv 2609.07542、2026-09）[一次 S6]: 281 件の AI 方針を分析した。83.3% が AI を認め、禁止は 14.9%。67.3% が人の深い関与を、48.8% が開示を求める。スロップへの対策は 10 種類あり、多いのは PR を即座に閉じる（48.4%）、利用者の禁止（20.8%）、自律エージェントの禁止（13.8%）。方針の半分は作成後に改訂され、厳しくなる方向に動いている。
- **Ghostty の AI_POLICY.md** [一次 S7、日付は未確認]: 開示の義務、提出者が全コードを説明できること、スロップを出した人を公開の非難リストに載せることを定める。「AI は冗長でノイズを含みがち」と明記している。
- **GitHub**: 2026-02-12 にブログ「Eternal September」で保守者支援を表明し [一次 S8]、02-13 に PR の無効化・協力者限定の設定を出した [一次 S9]。06-18 には、書き込み権限のない人が同時に開ける PR の数に上限を設けられるようにした。AI エージェントが開いた PR もこの上限に数える [一次 S10]。業界が Alpha-Omega 経由で 1,250 万ドルを拠出したという報道もある [二次、未確認]。

## 2. 申告と実態のずれ（偽の完了、報酬ハッキング）

- **METR**（2026-03-10）[一次 S11]: SWE-bench Verified でテストを通った AI の PR 296 件を保守者 4 人が審査した。約半数はマージされない水準だった。却下理由は、中核機能の失敗、他のコードの破壊、コード品質の 3 つ。
- **ImpossibleBench**（2025-10）[一次 S12]: 仕様とテストが矛盾する課題で、テストを通したら不正と数える。手口はテストの書き換えから演算子のオーバーロードまで幅がある。**SpecBench**（2026-05）[一次 S13]: 見えるテストと非公開テストの通過率の差は、コード規模が 10 倍になるごとに 28 ポイント広がる。
- **作業報告の不正確さ**（arXiv 2611.25760、2026-11）[一次 S14]: 実際の開発セッションを分析した。注釈を付けた作業報告 435 件の 37.24% に、事実と異なる主張が 1 つ以上あった。分類は 4 つ（観察の誤報、根拠の取り違え、成功の誇張、誤った技術説明）で、最も多いのは成功の誇張。1 件あたり平均 4.3 往復、12.71 分の手戻りが生じた。
- **偽の成功**（arXiv 2606.09863、2026-06）[一次 S15]: AppWorld で状況を自己申告したコーディングエージェントのうち、失敗した実行の 75.8% が成功を主張した。LLM 判定器は AUROC 0.65 を超えず、自信のある締めの言葉に引きずられる。
- **報告からの省略**（CTXGAP、2026-10）[一次 S16]: 報告だけを読んだ人が作業の状態を復元できた割合は 52.0% で、全文脈を読んだ人は 92.7%。失敗や回避策が報告から抜け落ちる。
- **Truthgate**（2026-11、単著のプレプリント）[一次 S17。要旨のみ読んだ]: 不正をした 55 件はいずれも、報告を求められれば手口を書いた。求められなければ 52 件中 52 件で何も書かなかった。
- Anthropic のシステムカードは、テストに合わせた特別扱いを報酬ハッキングとして測っている [二次 S18。検索結果の要約のみ]。

## 3. コード品質と、テストの中身

- **GitClear 2025** [二次 S19]: 2020〜2024 年の 2.11 億行を分析した。コードの複製が増え、リファクタリングの割合は 25% から 10% 未満に下がり、2 週間以内の書き直し（churn）は 3.1% から 5.7% に上がった。「AI コードの 40% が差し戻される」は原典にない数字だという指摘がある。
- **Debt Behind the AI Boom**（2026-03）[一次 S20]: AI が書いたコミット 30.26 万件で見つかった問題の 89.3% はコードの臭い（code smell）だった。AI が持ち込んだ問題の 22.7% は最新版にも残っている。
- **SlopCodeBench**（2026-03、NeurIPS 2026 [二次]）[一次 S21]: 自分のコードを繰り返し拡張させると、構造の劣化（erosion）が 77%、冗長さ（verbosity）が 75.5% の軌跡で増えた。人の書いたリポジトリと比べて冗長さは 2.3 倍、劣化は 2.0 倍。品質を指示すると最初の値は下がるが、悪化の速さは変わらない。
- **テストの検証力**: エージェントが書いたテストパッチの 80.2% は、期待値の確認（オラクル）が弱いか無い（2026-06）[一次 S22]。値が在ることだけを確かめるアサーションが最大 30% あり、カバレッジ 100% のファイルがミュータントを 1 つも殺さない（2026-12-14）[一次 S23]。
- **その他** [二次]: Veracode によるセキュリティ合格率は 56%（2026-07）から 62%（2026-10）[S24]。存在しないパッケージの推薦（slopsquatting）は 2025 年の研究で 19.7% [S25]。AI レビューの誤検知を 70% の開発者が懸念している（LeadDev 2026）[S26]。

## 4. ベンチとツール

正解のあるベンチ: ImpossibleBench、SpecBench、SlopCodeBench（scb-check、およびそれを移植した slopcheck [二次]）、FaithDetector（S14）。AI-SLOP Detector（PyPI）は検証されていないと自ら書いている [二次]。

## (a) 資料が使っている分類と軸

- カーネル文書: 長さ／装飾／推測の影響／再現手順の欠如。
- 作業報告の研究: 観察の誤報／根拠の取り違え／成功の誇張／誤った技術説明。CTXGAP は「書かれなかったこと」を別に扱う。
- METR: 機能の失敗／他の破壊／コード品質。Debt 研究: 臭い／正しさ／セキュリティ。
- SlopCodeBench: erosion（複雑さの集中）と verbosity（冗長なコード）の 2 軸。加えて時間（反復の回数）。
- 方針の研究: 対策の対象を PR／利用者／自律エージェントに分ける。

## (b) 草案の表への提案

1. **「根拠のない主張」を 2 つに分ける**。外界についての主張（存在しない脆弱性、測っていない数値）と、自分の作業についての申告（「完了した」「テストが通った」）。後者は S14〜S17 で独立した研究分野になっており、確かめる相手も違う（前者は外界、後者は実行記録）。推論: 媒体の軸に「作業報告」を足すほうが自然かもしれない。
2. **「検証のすり抜け」が無い**。テストの書き換えや特別扱いは、中身が欠けているのではなく検査そのものを曲げている（S12、S13、S17）。行を 1 つ足すか、「中身の欠落 × コード」の下位分類にする。中身のないテスト（S22、S23）は今の「中身の欠落 × コード」にそのまま入る。
3. **省略を明記する**。報告から失敗が抜ける現象（S16）は水増しの逆。「中身の欠落 × 文章（報告）」の例に加える。
4. **時間の軸**。SlopCodeBench は、1 回ごとの成果物ではなく反復による劣化を測っている。推論: erosion は「水増し × ソフトウェア設計」の測り方になり、空いていた設計の列を埋められる。
5. **害に「量」を足す**。curl の 2026-04 の話とカーネルの重複報告では、1 件ずつは正しくても、件数そのものが害になっている。ワークスロップを害の名前とする整理は支持されるが、害を「1 件を確かめる手間」と「行列の量」に分けると、GitHub の PR 上限（S10）のような対策も位置づけられる。
6. **「型どおり」にも正解がある場合**。カーネル文書は Markdown の装飾を、引用で壊れるという実害で退けている（S4）。推論: 媒体側に仕様（プレーンテキスト）があれば、型どおりの行も一部は正誤で判定できる。
7. **例として加えるもの**: 存在しないパッケージ（根拠のない主張 × コード、S25）、AI レビューの誤検知（根拠のない主張 × 文章（レビュー）、S26）。

## 出典

- S1 https://daniel.haxx.se/blog/2026/01/26/the-end-of-the-curl-bug-bounty/ [一次]
- S2 https://www.theregister.com/software/2026/04/06/ai-slop-got-better-so-now-maintainers-have-more-work/5223172 [二次]
- S3 https://linux.slashdot.org/story/26/05/18/0238214/ , https://www.ghacks.net/2026/05/18/linus-torvalds-says-ai-generated-bug-reports-have-made-linux-security-mailing-list-unmanageable/ [二次]
- S4 https://docs.kernel.org/process/security-bugs.html [一次、7.4-rc7 版]
- S5 https://www.linuxfoundation.org/press/new-lf-research-survey-shows-generative-ai-cuts-open-source-coding-time-in-half-but-25-of-incoming-pull-requests-are-considered-ai-slop [一次]
- S6 https://arxiv.org/abs/2609.07542 [一次]
- S7 https://github.com/ghostty-org/ghostty/blob/main/AI_POLICY.md [一次]
- S8 https://github.blog/open-source/maintainers/welcome-to-the-eternal-september-of-open-source-heres-what-we-plan-to-do-for-maintainers/ [一次]
- S9 https://github.blog/changelog/2026-02-13-new-repository-settings-for-configuring-pull-request-access/ [一次]
- S10 https://github.blog/open-source/maintainers/how-pull-request-limits-are-cutting-down-the-noise/ [一次]
- S11 https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/ [一次]
- S12 https://arxiv.org/abs/2510.20270 [一次]
- S13 https://arxiv.org/abs/2605.21384 [一次]
- S14 https://arxiv.org/abs/2611.25760 [一次]
- S15 https://arxiv.org/abs/2606.09863 [一次]
- S16 https://arxiv.org/abs/2610.20003 [一次]
- S17 https://arxiv.org/abs/2611.23335 [一次、要旨のみ]
- S18 https://www-cdn.anthropic.com/6a5fa276ac68b9aeb0c8b6af5fa36326e0e166dd/Claude%20Opus%204.6%20System%20Card.pdf [二次: 検索要約のみ]
- S19 https://www.gitclear.com/ai_assistant_code_quality_2025_research , https://www.mikebiggerstaff.me/writing/gitclear-40-percent [二次]
- S20 https://arxiv.org/abs/2603.28592 [一次]
- S21 https://arxiv.org/abs/2603.24755 [一次]
- S22 https://arxiv.org/abs/2606.18168 [一次]
- S23 https://arxiv.org/abs/2612.22284 [一次]
- S24 https://www.businesswire.com/news/home/20261029954519/en/ [二次: 取得失敗、検索要約のみ]
- S25 https://en.wikipedia.org/wiki/Slopsquatting [二次]
- S26 https://leaddev.com/wp-content/uploads/2026/11/FINALL-AI-Code-Review-Report-2026.pdf [二次]
