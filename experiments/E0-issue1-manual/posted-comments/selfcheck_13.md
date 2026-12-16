## 追記: 上記「付記」（np.int64）の自己検証（slop 判定）

- **事実か**: 事実。`PFSchedulerSUMIMO(batch_size=np.int64(2))` は init で TypeError になり、`OuterLoopLinkAdaptation` は通る（上記の再現スクリプトの出力どおり）。
- **実害**: 軽微。型ヒントは `Union[List[int], int]` で、`np.int64` は型ヒントの外。例外で止まるので静かな誤りはなく、`int()` で回避できる。
- **判定**: 虚偽はない。ただし重要度を書かずに「issue の範囲外で気づいた問題」として並べており、**価値の低い nit を問題の数に数えた、軽い過剰報告**にあたる。
