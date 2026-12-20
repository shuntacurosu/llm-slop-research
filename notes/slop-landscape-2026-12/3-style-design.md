# 調査 3: 文体とデザインのスロップ（2026-12-20 時点）

目的は、欠陥 × 媒体の 2 軸の表を、最近の動向に合わせて直すことです。この報告は文体、UI デザイン、ソフトウェア設計の 3 つを扱います。各項目に日付、出典番号、確認の度合いを付けました。「一次」は原典（論文の要旨、公式ページ、リポジトリ）を読んだもの、「二次」は報道や解説だけで確かめたものです。

## 1. 文章の手癖: 検出と対策

- **語句の指紋と抑制**（2025-10-16、[1]、一次）。Antislop は、人の文章より 1,000 倍以上多く出る語句があると報告しています。推論時のサンプラーは 8,000 以上のパターンを抑えます。微調整の手法 FTPO はスロップを 90% 減らし、GSM8K と MMLU の成績は保つか上げたとしています。
- **ベンチの合成点は順位を決められない**（2026-09-27、[2]、一次）。SlopBench は 18 モデル、19,928 出力を、表面の 4 つの振る舞いで採点しました（指定語数からのずれ、書き出しの反復、段落のリズム、決まった言い回し）。重みを 500 通り変えると、全順位が保たれる組は 1 つもありませんでした。著者は 4 つを別々に報告しています。EQ-Bench の slop score も、測るのは使い古された語句という 1 次元だけだと自ら書いています（[3]、一次）。
- **語より構造**（2026-09、[4]、一次）。SlopShape は会社ブログで、構造の特徴だけを使って AI の文章を macro-F1 97.0 で見分けました。各モデルが自分の文章を言い換えた後も 96.1 です。AI の文章には「整って、自分で予告する形」があると述べています。題で見返りを約束し、冒頭で論旨と構成を示し、最後に要約で言い直す形です。
- **論文のスロップ**（2026-09-30、[5]、一次）。各部分はもっともらしいのに、部分をつなぐ推論が崩れる失敗を、構造、論証、成果物の 3 区分で測っています。測った指標をそのままプロンプトで直させると reward hacking が起きる、とも報告しています。
- **手癖は移る**（2026-09-16、[6]、一次）。Graphite は 9 モデル 9 万本を人の文章 1 万本と比べ、約 13,000 の手癖を見つけました。65% は 1 つのモデル系統だけに出ます。よく知られた 11 の手癖は 21〜50% 弱まりましたが、同じ系統の新旧 2 版で共通する手癖は 45% だけでした。
- **Wikipedia の手引きも時期で分けた**（2026-12-20 に閲覧、[7]、一次）。em ダッシュの多用は「過去の兆候（2022〜2026 年 9 月）」へ移りました。代わりに、2026 年半ばからの兆候として「〜ではなく〜として扱うべき」という但し書きが加わり、2026 年 7 月の GPT-5.6 公開と時期が重なるとしています。
- **モデル側の変化**。OpenAI は、カスタム指示で em ダッシュを禁じれば守るようにしました（2025-11-14、[8]、二次）。Arena の分析では、Claude Opus 5.5 の em ダッシュは 1,000 語あたり 15.2 から 0.8 に減り、平均の回答長は 453 語から 481 語に伸びました（2026-09-26、[9]、二次。Arena の原データは未確認）。
- **生成と編集は痕跡が違う**（2026-08、[10]、一次）。AI に編集させた文章は、AI が生成した文章と別の文体特徴を示します。Nature Human Behaviour の解説は、88 万本の分析で文体の幅が狭まったとしています（2026-08-24、[11]、一次は要約のみ）。

## 2. UI デザインの「AI っぽさ」

- **原因の説明**（2025-11-12、[12]、一次）。Anthropic は、Inter、白地に紫のグラデーションへ寄る現象を distributional convergence と呼び、無難な選択が学習データの中心にあるためだと説明しました。
- **既定の見た目は動いた**（2026-09-03 更新、[13]、一次）。公式スキル frontend-design の現行版は、今の AI デザインが寄る 5 つの型を挙げています。クリーム地にセリフ体とテラコッタ（#D97757 付近、Anthropic 自身の色）、黒地に蛍光色 1 色、新聞風の罫線、同じ角丸カードを並べるもの、見出しの上の大文字ラベルや「→」付きのボタンです。
- **ベンダーで答えが違う**（日付未確認、[14][15]、一次）。OpenAI の GPT-5.4 向け指針も Inter と Roboto を避けるよう言います。一方で「単色の背景に頼らず、グラデーションなどで雰囲気を出す」とも書いています。Anthropic のスキルは、飾りのグラデーションを既定の型の 1 つに数えます。
- **コミュニティの道具**。Hallmark、Impeccable などの反スロップ用スキルがあります（[16]、二次。規則の数は出典ごとに食い違い、未確認）。

## 3. ソフトウェア設計

- **作りすぎを測る指標**（2026-12-02、[17]、一次）。14 のエージェント、6,790 組で、パッチの量が正解パッチの 0.67〜8.20 倍（中央値）でした。1〜1.5 倍の帯がいちばん解決率が高く、10 倍超の 34.8% に対し 59.6% です。「最小の変更にし、頼まれないテストや文書を足さない」という短い指示で、平均 40% 減りました。
- **生成されたプロジェクトの設計上の問題**（2026-04-07、[18]、一次）。Cursor で作った 10 件に、重複、複雑さ、長いメソッドなどが多く出ました。
- **設計文書の主張の検証**（2026-11-23、[19]、一次）。エージェント用の文脈ファイルにある依存規則の 18% は、書かれた日にすでに守られていませんでした。著者は「あるべき設計を書いていて、今の設計ではない」と述べています。
- 「design slop」「architecture slop」という言い方はブログにあります（[20]、二次。規模のある調査は見つからず）。

## (a) 出典が使う区分

- 情報の有用性、情報の質、文体の質の 3 区分（[21]、一次の要旨と二次）。
- 表面の 4 振る舞い（[2]）、構造の 11 次元（[4]）、構造・論証・成果物（[5]）。
- Wikipedia は内容、言語、文体、利用者向けの文言、書式、引用、編集要約で章を分け、さらに年代で分けています（[7]）。
- 一般利用者の研究は、作品そのものの欠陥と、配信の仕組みによる増幅を分けています（2026-10-09、[22]、一次）。

## (b) 草案への指摘

1. **「型どおり」には時期とモデルの属性が要ります。** 根拠は [6][7][13] です。手癖は系統ごとに違い、版が変わると入れ替わります。紫を避けよという指示の後には、クリームとテラコッタが新しい型になりました。推論: 語のブラックリストは古くなるので、各項目に「確認したモデルと時期」を付け、[1] のように基準の文章と比べて作り直す方法を載せるのが合います。
2. **「型どおり」を語と構造に分けることを提案します。** [4][5] では、構造の型は言い換えても残りました。語の型は言い換えや指示で消えます（[8][9]）。測り方が違うので、少なくとも項目のタグで分けるべきです。
3. **「型どおり」に正解はない、という草案の見立てを支持します。** ベンダー間で指針が逆です（[14] と [13]）。ベンチの合成点も順位を決められません（[2]）。bench では振る舞いを別々に報告する形が合います。
4. **「水増し」の行を 2 つに分けることを検討してください。** 頼まれた範囲の中の冗長さと、範囲の外への追加（頼まれないテスト、文書、例外処理）です。[17] は後者を測っています。テストを除くと削減は 40% から 14% に落ちるので、範囲外の追加が大半です。
5. **設計の列を埋める実例があります。** 根拠のない主張 × 設計には [19] の守られていない依存規則、水増し × 設計には [17] と [18] が当たります。
6. **「中身の欠落」は「的外れ」を含めて定義し直すとよいです。** [21] で最も強い予測因子は関連性と密度でした。正しく簡潔でも、問いに答えていない出力があります。推論: 「要件に照らす」の測り方はこれも拾えるので、行を増やさず定義を広げるのが最小の変更です。
7. **害は欄の外に置く、という草案の方針を支持します。** ただしワークスロップ（受け手の手間）のほかに、文体の均質化という害があります（[11]）。生成と編集で痕跡が違う点（[10]）は、検出の注意書きとして載せる価値があります。

## 出典

1. Antislop, arXiv 2510.15061, https://arxiv.org/abs/2510.15061 （一次）
2. SlopBench, arXiv 2609.33905, https://arxiv.org/abs/2609.33905 （一次）
3. EQ-Bench About, https://eqbench.com/about.html （一次。slop score の重み 60/25/15 は二次のみ、未確認）
4. SlopShape, arXiv 2609.15369, https://arxiv.org/abs/2609.15369 （一次）
5. Science or Slop?, arXiv 2610.00531, https://arxiv.org/abs/2610.00531 （一次）
6. Graphite, AI Tells, https://graphite.io/five-percent/research/ai-tells （一次）
7. Wikipedia:Signs of AI writing, https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing （一次。The Economist 2026-07-30 の em ダッシュ調査は孫引きで未確認）
8. TechCrunch, 2025-11-14, https://techcrunch.com/2025/11/14/openai-says-its-fixed-chatgpts-em-dash-problem/ （二次）
9. BleepingComputer, 2026-09-26, https://www.bleepingcomputer.com/news/artificial-intelligence/claude-opus-55-uses-95-percent-fewer-em-dashes-but-its-answers-are-getting-longer/ （二次）
10. AI Writers Have a Consistent Stylometric Footprint, but AI Editors Do Not, arXiv 2608.27855, https://arxiv.org/abs/2608.27855 （一次）
11. Nature Human Behaviour, Research Briefing, 2026-08-24, https://www.nature.com/articles/s41562-026-02549-7 （一次、要約のみ）
12. Anthropic, Improving frontend design through Skills, https://www.claude.com/blog/improving-frontend-design-through-skills （一次）
13. anthropics/skills frontend-design SKILL.md, https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md （一次。更新日はコミット履歴で確認）
14. OpenAI, Designing delightful frontends with GPT-5.4, https://developers.openai.com/blog/designing-delightful-frontends-with-gpt-5-4 （一次、公開日未確認）
15. OpenAI, Frontend prompt instructions, https://developers.openai.com/api/docs/guides/frontend-prompt （一次）
16. Hallmark / Impeccable の解説, https://dev.to/rams901/hallmark-stop-ai-generated-ui-slop-in-one-command-in-2026-3p9n , https://apidog.com/blog/impeccable-claude-code-skill/ （二次）
17. Don't Over-Engineer It, arXiv 2612.04613, https://arxiv.org/abs/2612.04613 （一次）
18. Beyond Functional Correctness, arXiv 2604.06373, https://arxiv.org/abs/2604.06373 （一次）
19. Does the Agent's Map Match the Territory?, arXiv 2611.29916, https://arxiv.org/abs/2611.29916 （一次）
20. AI Slop Isn't a Model Problem, 2025-12-23, https://grahamgilbert.com/blog/2025/12/23/ai-slop-isnt-a-model-problem/ （二次、個人ブログ）
21. Measuring AI "Slop" in Text, arXiv 2509.19163, https://arxiv.org/abs/2509.19163 （一次は要旨のみ。3 区分の名前と一致度 α は二次）
22. Defective, Amplified, Contested, arXiv 2610.14231, https://arxiv.org/abs/2610.14231 （一次）

未確認のもの: ResearchGate の論文「Anti-Slop UI」は題名しか見ていません。EQ-Bench の各モデルの slop score は、二次の出典どうしで数値が合いません。
