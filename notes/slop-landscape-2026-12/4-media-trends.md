# スロップ調査 4: 媒体・プラットフォームと 2025-2026 年の動向

目的: 欠陥 × 媒体の分類草案を、画像・動画・音楽・書籍・サイトでのスロップと、2025-2026 年のプラットフォームの対応に照らして見直す。表記: [一次] は原典を読んだもの、[二次] は報道や検索要約のみ、[未確認] は裏が取れないもの。

## 1. 語の使われ方

- 2025-11-24、Macquarie 辞典が "AI slop" を年間語に選んだ。定義は「生成 AI が作った低品質の内容。誤りを含むことが多く、利用者が求めていないもの」[一次 S2]。
- 2025-12-15、Merriam-Webster が "slop" を年間語に選んだ。定義は「通常は AI で大量に作られる低品質のデジタル内容」[二次 S1。原ページは取得できず]。American Dialect Society も同じ語を選んだ [二次 S3]。
- 2026-01、Kommers らが典型的な性質を 3 つ挙げた。見かけだけの有能さ、作る手間と読む手間の非対称、大量生産できること。変動の次元としては、目的、個人向けの度合い、非現実さの 3 つを挙げた [二次 S3。論文本体は未読]。
- 2025-09 の HBR の "workslop" は職場の受け手に生じる手間を指す。受け手の 40% が受け取り、1 件の処理に平均約 2 時間かかった [二次 S3]。
- 画質を問わず AI 画像全般を slop と呼ぶ用法もある [二次 S3]。

Inference: 語の中心は「大量の水増し・収益目当て」から、二方向に広がった。一つは「頼んでいない」「誤りを含む」といった個々の出力の質、もう一つは「AI 製というだけ」の蔑称である。

## 2. 規模

- Deezer: 2026-06 のピーク時に、新規アップロードの 50% 超が AI 生成曲だった。1 日平均 9 万曲 [一次 S13]。再生に占める割合は 1-3% で、大半は不正再生とされる [二次]。
- Spotify: 2025-09 までの 12 か月で、スパム曲 7,500 万曲超を削除した [一次 S12]。
- NewsGuard: 人手をほぼ介さない AI コンテンツファームを 6,032 サイト確認した (2026-12-10 更新) [一次 S15]。
- Kapwing (2026-06): TikTok の新規アカウントに表示された最初の 500 本のうち 294 本 (59%) が AI スロップだった。YouTube Shorts では 21% [二次 S8。原報告は未読]。
- Graphite: 英語の新規記事の約半分が AI 製で、2025 年から横ばいとされる。Google の検索結果に限ると 14% [未確認 S16]。

## 3. プラットフォームの対応

- YouTube: 2026-01-21、CEO の年次書簡で「AI スロップの管理」を優先課題に挙げた [二次 S7a]。2026-07-16 には、収益化できない inauthentic content を 3 類型に分けた。汎用・反復・テンプレート型、不快・扇情的な内容、健康や金融を語る AI ペルソナの 3 つで、AI 製かどうかは問わない [二次 S7b]。
- Spotify: 2025-09、スパムフィルタ、声のなりすまし規則、クレジットでの AI 開示を導入した [一次 S12]。2026-08-11 には AI Persona バッジを発表し、該当アーティストを既定で推薦から外した。バッジが示すのは名義の素性で、制作方法ではない [一次 S12b]。
- Deezer: 完全 AI 曲にタグを付けて推薦から外し (2025 年から)、不正再生に使われた曲と 6 か月再生のない曲を削除する [一次 S13]。
- Snapchat (2026-07-31): Spotlight の推薦対象を人が作った動画に限った [二次 S11]。
- LinkedIn: 2026-08 から全投稿に「Seems like AI slop」報告を付けた。100 万人超が使い、AI スロップと分類された投稿の閲覧は 40% 減った [一次 S10]。
- Google 検索: scaled content abuse の定義は「作り方を問わず」大量の無価値ページを対象とし、例に生成 AI を挙げる [一次 S14]。2026-05 に AI Overviews へも適用したとされる [未確認]。
- Amazon KDP: 2026-09-21 から、新規タイトルの作成を形式ごとに週 2 件までに制限した [二次 S22]。AI 対策が目的かは公式文から確認できない [未確認]。
- 広告: Pixability が 2026-10-01、YouTube 上の広告目当ての AI チャンネルを避ける製品を出した [一次 S17]。

## 4. 来歴と規制

- CAI は 2026-01 時点で会員 6,000 超。Pixel 10 が C2PA に対応した [一次 S18]。メタデータは再エンコードで消える [二次]。
- EU: 2026-06-10 に AI 生成物の表示に関する実務規範が確定し、AI Act 第 50 条は 2026-08-02 から適用された。ラベルは "AI GENERATED" と "AI MODIFIED" に分かれる [二次 S19]。

## 5. 世論と影響研究

- Pew (2025-09): 76% が AI 製かどうかを見分けることは重要と答えた一方、53% が見分ける自信がないと答えた [二次 S20a]。Pew (2026-12-09): 72% が AI の進歩は速すぎると答えた (2026-02 は 63%) [一次 S20b]。
- モデル崩壊: Yi ら (ICLR 2026) によると、外部の検証者を入れれば崩壊は避けられるが、検証者が完全でない限り改善は頭打ちになる [一次 S21。要旨のみ]。本番の大規模モデルで崩壊が起きた証拠は乏しいとの指摘がある [二次]。
- 文章の測定: Shaib ら (2025-09) は、slop かどうかの二値判定は主観的だが、一貫性・関連性と相関すると報告した [一次 S4。要旨のみ]。SlopBench (2026-09) は表層の 4 挙動でモデルを順位付けしたが、重みを変えると順位が保てなかった [一次 S5]。

## (a) 情報源が使う分類・軸

- 性質: 見かけだけの有能さ、手間の非対称、大量生産 (Kommers)。
- 次元: 情報の有用性、情報の質、文体の質 (Shaib ら、二次要約)。目的、個人向けの度合い、非現実さ (Kommers)。
- 運用上の類型: 反復・テンプレート、扇情、AI ペルソナ (YouTube)。スパム、なりすまし、開示、名義の素性 (Spotify)。来歴は生成と改変の区別 (EU, C2PA)。
- 判定基準は 2 系統ある。質で判定する側 (YouTube、Google、LinkedIn) は AI 製かどうかを問わない。出自で判定する側 (Snapchat、Deezer、Spotify の Persona) は完全 AI 製かどうかを代理指標に使う。

## (b) 草案に欠けるもの、統合・分割の候補

1. 媒体軸に、画像・動画・音楽・書籍・ウェブサイトが無い。一般語としての slop の中心はここにある (S1, S2, S8, S13)。列を足すか、対象外と明記するかを決める必要がある。
2. 「出所の偽り」が欠陥の行に無い。AI ペルソナ、声のなりすまし、未開示の AI は、各社が品質と別枠で扱う (S7b, S12, S19)。根拠のない主張の一種として扱うこともできるが、確かめる手段が来歴情報であり、測り方が違う。Inference: 別の行にするか、根拠のない主張の下位タグにするとよい。
3. 「扇情・釣り」も欠陥の行に無い。YouTube の第 2 類型と Pixability の clickbait が該当する。Inference: 型どおりとは別物で、狙いは受け手の注意である。
4. 量は欠陥のセルではなく、出し手単位の性質として扱える。各社は「チャンネルの多くが該当」「大量のページ」「1 日のアップロード数」で判定する (S7b, S14, S13)。Inference: 個々の出力の欠陥と、出し手単位の量産を別の属性にする。
5. 「型どおりには正誤が無い」は、出し手単位なら測れる。同じ出し手の出力どうしの反復は数えられる (S5 の書き出しの反復、YouTube の反復基準)。ただし S5 が示すとおり、合成した点数は安定しない。
6. 害の受け手は 2 種類ある。workslop は直接の受け手の害だが、ファーム型のスロップは共有地の害である。対象は推薦フィード、検索、広告主、ロイヤリティの希釈、学習データ (S13, S17, S21)。Inference: 害を名前で呼ぶなら workslop と並べて共有地側の名前も要る。
7. Writing tells と Template looks の統合は、情報源の側でも支持される。YouTube の「テンプレート型」は媒体を問わない。

## 出典

- S1 https://techcrunch.com/2025/12/15/merriam-webster-names-slop-the-word-of-the-year/ (2025-12-15) [二次]
- S2 https://www.macquariedictionary.com.au/macquarie-dictionary-word-of-the-year-for-2025/ (2025-11-24) [一次]
- S3 https://en.wikipedia.org/wiki/AI_slop (Kommers ら "Why Slop Matters", ACM AI Letters, 2026; HBR workslop, 2025-09) [二次]
- S4 https://arxiv.org/abs/2509.19163 (v1 2025-09-23, v3 2026-10-16) [一次・要旨]
- S5 https://arxiv.org/abs/2609.33905 (2026-09-27) [一次・要旨]
- S7a https://www.cnbc.com/2026/01/21/youtube-chief-says-managing-ai-slop-is-a-priority-for-2026-.html [二次。書簡を引用]
- S7b https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/ [二次。YouTube の規約ページは未読]
- S8 https://thenextweb.com/news/tiktok-ai-slop-59-percent-new-users-kapwing-study (2026-06-21) [二次]
- S10 https://news.linkedin.com/2026/how-linkedin-is-tackling-ai-slop [一次]; https://techcrunch.com/2026/07/30/linkedin-adds-a-button-to-report-ai-generated-slop/ [二次]
- S11 https://techcrunch.com/2026/07/31/snapchat-no-longer-rewards-fully-ai-generated-spotlight-content/ [二次]
- S12 https://newsroom.spotify.com/2025-09-25/spotify-strengthens-ai-protections/ [一次]
- S12b https://newsroom.spotify.com/2026-08-11/ai-persona-badges-transparency/ [一次]
- S13 https://newsroom-deezer.com/2026/07/ai-music-exceeds-50-percent-daily-uploads-deezer/ (2026-07-21) [一次]
- S14 https://developers.google.com/search/docs/essentials/spam-policies [一次]; https://ppc.land/google-spam-policies-now-officially-cover-ai-overviews-and-ai-mode-in-search/ [未確認]
- S15 https://www.newsguardtech.com/special-reports/ai-tracking-center/ (2026-12-10 更新) [一次]
- S16 https://kompozy.io/guides/ai-generated-web-content-statistics [未確認。Graphite の原典は未読]
- S17 https://www.pixability.com/about/news/pixability-launches-new-solution-to-help-advertisers-avoid-ai-slop-on-youtube (2026-10-01) [一次]
- S18 https://contentauthenticity.org/blog/the-state-of-content-authenticity-in-2026 (2026-01-18) [一次]
- S19 https://ec.europa.eu/commission/presscorner/detail/en/ip_26_1328 (2026-06-10) [二次。検索要約経由で、原文は未読]
- S20a https://www.pewresearch.org/science/2025/09/17/how-americans-view-ai-and-its-impact-on-people-and-society/ [二次]
- S20b https://www.pewresearch.org/internet/2026/12/09/americans-views-of-ai-turned-more-negative-in-2026/ [一次]
- S21 https://mlanthology.org/iclr/2026/yi2026iclr-escaping/ [一次・要旨]
- S22 https://www.kdpcommunity.com/s/article/KDP-Title-Creation-Limits-Update [二次。検索要約のみ]
- 背景 (2024-2025、二次): Stanford Internet Observatory の Facebook AI 画像スパム研究 https://cyber.fsi.stanford.edu/news/ai-spam-accounts-build-followers 、Velvet Sundown https://www.washingtonpost.com/entertainment/music/2025/07/08/velvet-sundown-artificial-intelligence-spotify/ 、Wikipedia の削除基準 G15 https://www.pcworld.com/article/2870079/wikipedia-goes-to-war-against-ai-slop-articles-with-new-deletion-policy.html
