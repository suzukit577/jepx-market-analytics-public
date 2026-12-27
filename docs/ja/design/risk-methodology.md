# リスク計測の定義

[English](../../design/risk-methodology.md) · [文書一覧](../index.md)

更新日：2026-11-15

## 最初に読む概要

### 目的

この分析は、東京エリアで各コマ1 MWhを購入する共通条件を置き、損失分布の作り方によってVaRとExpected Shortfallがどれだけ変わるかを比較する。さらに、各評価日より前のデータだけで推定した値が、その後の実績に合うかを時間順に検証する。

VaRは「損失が起きる確率」ではなく、損失分布の上側分位点である。95% VaRが校正されていれば、同じ条件を繰り返したとき、実現損失がVaRを上回る割合は約5%になる。実現損失がVaRより大きい事象を、この文書では**VaR超過**と呼ぶ。

| 用語・検定 | 何を表すか | この分析で確認すること |
| --- | --- | --- |
| VaR | 信頼水準 $\alpha$ における損失の上側分位点 | 実現損失が閾値を上回る割合が $1-\alpha$ に近いか |
| Expected Shortfall | VaRを超える側の損失の平均 | 超過時の損失規模をどの程度捉えるか。現状は記述診断で、正式なES検定ではない |
| Kupiec検定 | 超過の総数だけを見る無条件カバレッジ検定 | 95%なら約5%、99%なら約1%という超過率に整合するか |
| Christoffersen独立性検定 | 超過の並び方を見る検定 | 1回超過した後に超過が続きやすくなっていないか |
| 条件付きカバレッジ検定 | 超過率と独立性を合わせた検定 | 頻度と時間的な集中の両方に整合するか |

検定のp値が5%未満なら、固定したモデルと評価条件では帰無仮説を棄却する。ただし、この形式的な読み方は超過指標を独立試行として扱える場合に限る。日次で同じVaRを48コマへ適用するバックテストでは、同日内の閾値共有と価格系列の依存によりこの前提を満たさないため、コマ単位のKupiec・Christoffersen p値は記述的な参考値とし、モデルの採否には使わない。実測超過率、日単位の超過episode、将来の日単位block bootstrapを優先する。5%以上でもモデルが正しいと証明したことにはならない。

### 固定パラメータ

| 対象 | 固定値 | 役割 |
| --- | --- | --- |
| 単位エクスポージャー | 東京エリア各コマ1 MWh購入 | 手法を同じ円単位で比べる。実在事業者の数量ではない |
| 価格差 | 前日同コマとの差、48コマlag | 同じ受渡時刻の前日変化を損失へ換算する |
| 信頼水準 | 95%、99% | 想定超過率をそれぞれ5%、1%とする |
| ローリング推定窓 | 各評価日の直前365日 | 評価日以降の情報を使わない |
| EWMA半減期 | 30日 | 直近の分散を重くする。評価結果から最適化していない |
| 基準モンテカルロ | 100,000シナリオ、seed 20261004 | 正規分布の解析解との計算整合性を確認する |
| 価格曲線の全期間比較 | 5方式、各100,000本、seed 20261008 | 日次再標本化と分布仮定による翌日48コマ曲線の差を示す |
| 価格曲線のローリング検証 | 各評価日・各方式2,000本 | 直前365日で再校正し、翌日の実績で検証する |
| 価格範囲 | 0.01〜1,000円/kWh | 数値発散を防ぐ分析上の境界 |
| 日次状態モデル | 加法差、EWMA半減期30日、5因子 | 48コマを同時生成し、コマ方向へ分散を累積しない |

### 詳細の読み分け

| 読みたい内容 | 参照先 |
| --- | --- |
| 損失をどう定義し、VaR・Expected Shortfallをどう計算するか | [損失系列](#損失系列)、[VaRとExpected Shortfall](#varとexpected-shortfall)、[全期間で比較した3つの方法](#全期間で比較した3つの方法) |
| 乗法・加法・EWMA再標本化、因子正規、日次OUで翌日48コマをどう生成するか | [翌日価格曲線シナリオの比較](#翌日価格曲線シナリオの比較) |
| 未知期間で想定確率が合うかをどう判定するか | [バックテスト](#バックテスト)、[Kupiec無条件カバレッジ検定](#kupiec無条件カバレッジ検定)、[Christoffersen独立性検定](#christoffersen独立性検定) |

## 記号と定義域

市場因子の添字集合を $\mathcal J$ とし、観測した30分コマを通し番号で表す添字集合を $\mathcal T\subseteq\mathbb Z$ とする。市場因子はシステムプライスと9エリアの価格差で構成するため、因子数は $d=|\mathcal J|=10$ である。前日と同じコマを比較できる時点だけを、次の集合で表す。

```math
\mathcal T_\Delta
=
\{t\in\mathcal T\mid t-48\in\mathcal T\}
\subseteq
\mathcal T.
```

時点 $t$ の市場因子ベクトルを $\mathbf f_t$ とし、前日差には $\Delta\mathbf f_t$ を用い、MWh単位の線形エクスポージャー係数を $\mathbf w$ とする。48コマは30分値の1日に相当する。各記号の定義域と損失単位は次のとおりである。

```math
\Delta\mathbf f_t
=
\mathbf f_t-\mathbf f_{t-48},
\qquad
\mathbf f_t=(f_{j,t})_{j\in\mathcal J}\in\mathbb R^d,\qquad
\Delta\mathbf f_t,\mathbf w\in\mathbb R^d,
\qquad
L_t\in\mathbb R,
\qquad
t\in\mathcal T_\Delta.
```

$\mathbf f_t$ と $\Delta\mathbf f_t$ の価格単位は円/kWhである。線形エクスポージャー係数 $\mathbf w$ の単位はMWhであり、損失 $L_t$ の単位は円である。

## 価格感応度、エクスポージャー係数、Greeks

JEPX価格感応度は、売りまたは買いの数量を所定のMWだけ変化させた場合に公表される仮想システムプライス応答である。市場の需給曲線に関する離散的な応答であり、現在の損失計算へ直接入力していない。

$\mathbf w$ は、保有数量を市場因子の列へ対応付ける線形エクスポージャー係数である。評価モデルから微分して求める量ではない。デリバティブ評価額を $V$ 、原資産価格を $S$ 、ボラティリティを $\sigma$ とした場合のGreeksは、例えば次の偏微分として定義される。

```math
\text{Delta}=\frac{\partial V}{\partial S},
\qquad
\text{Gamma}=\frac{\partial^2 V}{\partial S^2},
\qquad
\text{Vega}=\frac{\partial V}{\partial\sigma}.
```

現在の実装はデリバティブ評価関数を持たないため、Greeksを計算していない。また、 $\Delta\mathbf f_t$ の $\Delta$ は前日差を表す差分記号であり、Greek Deltaではない。EWMA半減期などを変える比較はパラメータの感度分析であり、これもGreeksとは区別する。

## 損失系列

市場因子価格の上昇を損失として扱い、円建ての損失を次で定義する。

```math
L_t = 1{,}000 \cdot \mathbf{w}^{\mathsf{T}} \Delta\mathbf{f}_t.
```

正のエクスポージャー係数を持つ因子が上昇すると、損失が増える。東京エリア1 MWh購入の設定では、システムプライスと東京エリア価格差の係数を各1 MWhとする。2つの因子を足すと東京エリア価格になる。ここで $L_t$ は、東京エリア価格変化を円へ換算した値である。

この設定は計算方法を比べるための基準である。実在事業者の需要、発電量、契約、ヘッジ、インバランス料金は含まない。

## 計測値の位置づけ

ここで計算するのは、単位エクスポージャーに対する市場価格因子のベンチマークである。実在事業者のポートフォリオVaR、収益リスク、ヘッジ後損益ではない。

VaRとExpected Shortfallは、与えた損失分布を要約する関数である。価格スパイク、平均回帰、時変分散を表現できるかは、指標ではなく損失分布とシナリオの作り方に依存する。

## VaRとExpected Shortfall

確率空間 $(\Omega,\mathcal F,\mathbb P)$ 上の実数値損失を $L:\Omega\to\mathbb R$ とし、信頼水準を $\alpha\in(0,1)$ とする。VaRは損失分布の $\alpha$ 分位点である。現在の実装では、上側の損失を測るため $\alpha\in(0.5,1)$ に制限している。

```math
\text{VaR}_{\alpha}(L)
=
\inf\{l\in\mathbb R\mid\mathbb P(L\le l)\ge\alpha\}.
```

Expected Shortfallは、VaRより上側にある分位点の平均と定義する。

```math
\text{ES}_{\alpha}(L)
=
\frac{1}{1-\alpha}
\int_{\alpha}^{1}
\text{VaR}_{u}(L)\,du.
```

損失分布が連続なら、この値は $\mathbb E[L\mid L\ge\text{VaR}_{\alpha}(L)]$ と一致する。

有効な損失標本数を $n\in\mathbb N$ とする。有限標本のヒストリカル法ではnearest-rank法でVaRを選び、上側 $n-\lfloor\alpha n\rfloor$ 個の平均をExpected Shortfallとする。補間方法によって値が変わるため、この選択を実装と結果文書で固定している。

## 全期間で比較した3つの方法

### ヒストリカル法

観測した $L_t$ の経験分布をそのまま使う。分布の非対称性や実際に起きた価格スパイクを残せる一方、観測していない規模の損失は生成できず、古い期間と直近の期間を同じ重みで扱う。

### 分散共分散法

損失の平均を $\mu_L\in\mathbb R$ とし、標準偏差を $\sigma_L\in\mathbb R_{\ge 0}$ とする。損失分布は $L\sim\mathcal{N}(\mu_L,\sigma_L^2)$ と近似する。市場因子変化の標本共分散行列を、対称半正定値な $\Sigma\in\mathbb R^{d\times d}$ とすると、

```math
\sigma_L
=
1{,}000\sqrt{\mathbf{w}^{\mathsf T}\Sigma\mathbf{w}}.
```

標準正規分布の分位点を $z_\alpha$ とし、密度を $\phi$ とすれば、

```math
\text{VaR}_{\alpha}=\mu_L+z_{\alpha}\sigma_L,
```

```math
\text{ES}_{\alpha}
=
\mu_L+\sigma_L\frac{\phi(z_{\alpha})}{1-\alpha}.
```

計算が速く、因子ごとの寄与を追いやすい。ただし、電力価格に見られる急騰、非対称性、時期による分布の変化は正規分布では表しにくい。

### 正規モンテカルロ法

シナリオ数を $S\in\mathbb N$ とし、シナリオの添字集合を $\mathcal S=\{1,\ldots,S\}$ とする。市場因子変化の標本平均 $\hat{\boldsymbol\mu}\in\mathbb R^d$ と標本共分散 $\hat\Sigma\in\mathbb R^{d\times d}$ から、各 $s\in\mathcal S$ について次の乱数を生成する。

```math
\Delta\mathbf{f}^{(s)}
\sim
\mathcal{N}(\hat{\boldsymbol\mu},\hat\Sigma).
```

生成した各シナリオを同じ損失式へ通す。現在の実装は分散共分散法と同じ正規分布を仮定している。このため、2つの値が近いことは実装の整合性を確認する材料にはなるが、モンテカルロ法を採用するだけでは、分布の裾に対する表現力は改善しない。

各シナリオは、同一の多変量正規分布から独立に抽出した1期間の因子変化であり、価格曲線は生成していない。次節の価格曲線シナリオ比較とは目的と校正対象が異なる。

## 翌日価格曲線シナリオの比較

受渡日を $d$ 、30分コマの集合を $\mathcal H=\{1,\ldots,48\}$ とする。評価時点 $t_d$ で生成するシナリオ $s\in\mathcal S$ は、翌日の48商品を同時に表す価格ベクトルである。

```math
\mathbf P_d^{(s)}
=
\left(P_{d,h}^{(s)}\right)_{h\in\mathcal H}
\in
[P_{\min},P_{\max}]^{48}.
```

$P_{\min}$ と $P_{\max}$ は $0<P_{\min}<P_{\max}$ を満たす価格境界である。 $h$ は受渡順のコマを表し、シミュレーション中に新しい市場情報を30分ごとに観測する時刻ではない。このため、現在の出力を公開文書では**翌日価格曲線シナリオ**と呼ぶ。全方式が48コマを1つの日次状態として同時に生成し、コマ順を時間発展のstepとして扱わない。

現在のシナリオは1受渡日だけを対象とする。複数日 $D\in\mathbb N$ にわたる $\left(P_{d+k,h}\right)_{k\in\{0,\ldots,D-1\},h\in\mathcal H}$ も、観測時点 $t$ と受渡時点 $T$ を分けた先渡曲線 $F(t,T)$ も生成していない。内部の分析ID、CLI、モジュール名に残る`path`は既存成果物との互換識別子であり、この適用範囲を広げない。

乗法・加法・EWMAフィルタ付きの日次変化ベクトル再標本化、因子正規、コマ別日次OUを曲線生成規則として実装する。モデル集合を次で定義し、各 $m\in\mathcal M_{\text{curve}}$ から同じ数のシナリオ曲線を生成する。

```math
\mathcal M_{\text{curve}}
=
\{\text{MultiplicativeBootstrap},\text{AdditiveBootstrap},
\text{FilteredBootstrap},\text{FactorGaussian},\text{DailyOU}\}.
```

日次変化ベクトル再標本化は、校正窓内の連続する受渡日 $u-1,u$ から48次元の同コマ対数変化を作る。

```math
\mathbf r_u
=
\left(
\log P_{u,h}-\log P_{u-1,h}
\right)_{h\in\mathcal H}
\in\mathbb R^{48}.
```

シナリオごとに観測済みの $\mathbf r_u$ を1本選び、予測日前日の曲線へコマ別に掛ける。

```math
P_{d,h}^{(s)}
=
P_{d-1,h}\exp\left(r_{u_s,h}\right),
\qquad
u_s\sim\text{Uniform}(\mathcal D_{\text{calibration}}).
```

この基準は48コマの同時変化を分解しないため、コマ間依存と同じコマの前日差を経験的に残す。一方、0.01円/kWh付近の価格を対数化すると変化が大きくなるため、加法版も比較する。加法変化ベクトルを $\Delta\mathbf P_u=\mathbf P_u-\mathbf P_{u-1}$ とし、次で生成する。

```math
\mathbf P_d^{(s)}
=
\mathbf P_{d-1}+\Delta\mathbf P_{u_s}.
```

EWMAフィルタ付き再標本化は、校正窓の平均変化 $\bar{\boldsymbol\Delta}$ を引き、日次スカラー分散 $v_u$ を半減期30日のEWMAで更新する。日 $u$ の標準化残差は当日の変化を $v_u$ へ加える前に計算し、尺度の先読みを防ぐ。

```math
\mathbf z_u
=
\frac{\Delta\mathbf P_u-\bar{\boldsymbol\Delta}}{\sqrt{v_{u-1}}},
\qquad
v_u
=
\lambda v_{u-1}
+
(1-\lambda)\frac{1}{48}
\lVert\Delta\mathbf P_u-\bar{\boldsymbol\Delta}\rVert_2^2.
```

予測時は観測済みの $\mathbf z_u$ を再標本化し、直近の尺度へ戻す。

```math
\mathbf P_d^{(s)}
=
\mathbf P_{d-1}
+
\bar{\boldsymbol\Delta}
+
\sqrt{v_D}\mathbf z_{u_s}.
```

因子正規モデルは、中心化した加法変化行列の特異値分解から上位 $k=5$ 因子を取り、因子得点とコマ別残差を独立な正規分布から生成する。負荷行列を $B\in\mathbb R^{48\times k}$ 、因子尺度を $\boldsymbol\sigma_f$ 、残差尺度を $\boldsymbol\sigma_e$ とする。

```math
\mathbf P_d^{(s)}
=
\mathbf P_{d-1}
+
\bar{\boldsymbol\Delta}
+
B\left(\boldsymbol\sigma_f\odot\boldsymbol\varepsilon_f^{(s)}\right)
+
\boldsymbol\sigma_e\odot\boldsymbol\varepsilon_e^{(s)}.
```

コマ別日次OUは、各コマの全日平均 $m_h$ を除いた残差 $X_{u,h}=P_{u,h}-m_h$ に、日方向のAR(1)を別々に推定する。AR係数はコマ別に持つが、48コマのinnovationは同じ日のベクトルとして扱い、校正窓で推定した共分散行列 $\Sigma_\eta$ から同時生成する。

```math
X_{d,h}^{(s)}
=
\theta_h
+
\phi_h\left(X_{d-1,h}-\theta_h\right)
+
\eta_h^{(s)},
\qquad
0\le\phi_h<1,
\qquad
\boldsymbol\eta^{(s)}\sim\mathcal N(\mathbf 0,\Sigma_\eta).
```

これは受渡コマ間のOUではなく、同じコマを日方向へ追う平均回帰モデルである。innovation共分散は固有値を0以上へ丸めた半正定値行列として保存し、独立なコマ別ショックによる累積損失分散の過小評価を避ける。全方式の出力は最後に価格境界へ収める。季節や市場状態で再標本化対象を条件付けず、因子数・EWMA半減期も固定値である。この比較は生成仮定によるモデルリスクを示すシナリオ分析であり、ローリングVaRの代替ではない。

校正と検証は、観測した価格の経験分布に基づく統計的な確率測度 $\mathbb P$ の下で行う。デリバティブ評価のためのリスク中立測度 $\mathbb Q$ への変換は行わず、ここで得た分布をオプション価格や無裁定な先渡価格へ読み替えない。

価格は市場下限 $P_{\min}=0.01$ 円/kWhと分析上限 $P_{\max}=1{,}000$ 円/kWhへ制限する。上限は数値発散を防ぐ仮定なので、結果文書では必ず記載し、上限感度を未検証の制約として扱う。修正版の固定結果は[翌日価格曲線シナリオの再評価](../results/path-risk-v3.md)に記録し、[旧v2](../results/path-risk-v2.md)も履歴として残す。

### 価格曲線シナリオのローリング検証

全期間で校正したシナリオ比較とは別に、評価日 $d$ の直前365暦日だけで5方式を再校正する。校正窓は完全な48コマを持つ連続日だけを受け付け、評価日以降の価格を含めない。各方式は評価日ごとに2,000本のシナリオ曲線を生成し、乱数seedを評価日と方式の組へ固定する。

1コマの一様購入量を $v=1$ MWh、前日の実現価格を基準曲線 $P_{d-1,h}$ とする。実現した翌日累積購入損失とシナリオ $s$ の損失は次で定義する。

```math
L_d^{\text{realized}}
=
1{,}000v\sum_{h\in\mathcal H}(P_{d,h}-P_{d-1,h})
\in\mathbb R,
```

```math
L_{m,d}^{(s)}
=
1{,}000v\sum_{h\in\mathcal H}
(P_{m,d,h}^{(s)}-P_{d-1,h})
\in\mathbb R,
\qquad
s\in\mathcal S.
```

各日のシナリオ損失分布からVaRとExpected Shortfallを求め、実現累積損失がVaRを上回ったかを日次系列としてKupiec・Christoffersen検定へ渡す。超過日の実現損失と予測Expected Shortfallの差は記述診断として残すが、形式的なES検定とはみなさない。

曲線全体の形も確認するため、各コマ $h$ についてシナリオ価格の中央 $\alpha$ 区間を作り、48コマに占める実現価格の被覆率を日ごとに計算する。これは累積損失VaRと異なる対象であり、点別区間の平均被覆が目標へ近くても、累積購入損失のVaR適合性を保証しない。

区間被覆だけでは、中心からのずれと分布の広さを同時に比較できない。このため、各コマの経験分布 $F_h$ と実現価格 $y_h$ に対するCRPSを48コマで平均する。 $X_h,X_h'$ は $F_h$ から独立に得る価格とする。

```math
\mathrm{CRPS}(F_h,y_h)
=
\mathbb E|X_h-y_h|
-
\frac{1}{2}\mathbb E|X_h-X_h'|.
```

48次元の共同分布 $F$ はEnergy Scoreで評価する。シナリオ曲線を $\mathbf X,\mathbf X'\in\mathbb R^{48}$ 、実現曲線を $\mathbf y\in\mathbb R^{48}$ とし、尺度を1コマ当たりへそろえるためユークリッド距離を $\sqrt{48}$ で割る。

```math
\mathrm{EScore}(F,\mathbf y)
=
\mathbb E\left[\frac{\|\mathbf X-\mathbf y\|_2}{\sqrt{48}}\right]
-
\frac{1}{2}
\mathbb E\left[\frac{\|\mathbf X-\mathbf X'\|_2}{\sqrt{48}}\right].
```

CRPSとEnergy Scoreはいずれも小さい方がよい。CRPSの経験分布計算は全シナリオを使い、Energy Scoreの第2項は計算量を二乗に増やさないため、生成順序を1つ循環移動した固定対で近似する。Energy Scoreは高次元の依存構造の誤りに対する感度が弱いことがあるため、最小値だけで共同分布を採用しない。累積購入損失の被覆と、以下のvariogram score・コマ間相関診断を併記する。評価設計と採用判定は[評価設計と判定規則](evaluation-design.md)を参照する。

### 依存構造と高価格日の補助診断

v3の再評価では、[Scheuerer・Hamill（2015）](https://doi.org/10.1175/MWR-D-14-00269.1)のvariogram scoreを加える。次数を0.5、異なるコマ対の重みを等しく固定し、全1,128対で平均する。シナリオ数を $S=|\mathcal S|$ とし、シナリオ $s$ のコマ $h$ の価格を $x_h^{(s)}$ とすると、

```math
\text{VS}_{0.5}
=\frac{1}{\binom{48}{2}}
\sum_{h<k,\ h,k\in\mathcal H}
\left(
|y_h-y_k|^{0.5}
-\frac{1}{S}\sum_{s\in\mathcal S}|x_h^{(s)}-x_k^{(s)}|^{0.5}
\right)^2.
```

単位は円/kWhで、小さい方がよい。このスコアはコマ共通の価格移動を識別しないため、CRPSや累積損失の検証と併用する。次数や対の重みを実行結果から選び直さない。

各評価日には、生成したシナリオ間で求めたコマ対のPearson相関を平均する。価格境界への切断後の曲線を使い、一定値のコマを含む対は未定義として除外し、有効対数も保存する。有効対がない場合は欠測を返す。これは生成分布が持つ依存の記述であり、実績への適合スコアではない。直前日価格はシナリオ間で共通なので、価格から同コマの参照価格を引いても相関は変わらない。

高価格日は、直前365日の日最大価格の経験95%分位点を当日の日最大価格が厳密に上回る日とする。分位点は線形補間で求め、閾値、予測超過確率、実現した超過を保存する。閾値はモデル間で共通とし、評価日の実績を含めない。この事象は価格水準の上振れであり、前日基準の購入損失VaR超過とは異なる。予測確率と実現率の差は補助診断に限定する。

## バックテスト

### 時間順の推定

評価日集合を $\mathcal D_{\text{test}}$ とし、推定窓を $W=365$ 日とする。各評価日 $d\in\mathcal D_{\text{test}}$ について、受渡日が $[d-W,d)$ に属する損失だけを推定に使う。評価日以降の実現値は推定標本へ含めない。

```math
\mathcal T_{\text{train},d}
=
\{t\in\mathcal T_\Delta\mid d-W\le \text{date}(t)<d\},
\qquad
|\mathcal T_{\text{train},d}|=365\times48=17{,}520.
```

方法 $m\in\mathcal M$ と信頼水準 $\alpha\in\{0.95,0.99\}$ に対し、推定標本から日次の予測値 $V_{m,\alpha,d}\in\mathbb R$ を求める。現在の無条件ベースラインでは、同じ日の48コマへ同じ予測値を適用する。

```math
I_{m,\alpha,t}
=
\mathbf 1(L_t>V_{m,\alpha,\text{date}(t)}),
\qquad
t\in\mathcal T_{\text{test}}.
```

#### 季節・時間帯別ヒストリカル法

予測時点で確定している暦月と受渡時間だけを条件に使う。季節の集合を $\mathcal K$ 、6時間帯の集合を $\mathcal H$ とし、条件集合を $\mathcal G=\mathcal K\times\mathcal H$ とする。各時点の条件を $g(t)\in\mathcal G$ で表す。

評価日 $d$ と条件 $g\in\mathcal G$ に対する推定標本は次の部分集合である。

```math
\mathcal T_{\text{train},d,g}
=
\{t\in\mathcal T_{\text{train},d}\mid g(t)=g\}
\subseteq
\mathcal T_{\text{train},d}.
```

条件付きヒストリカルVaRは、この集合に含まれる損失のnearest-rank分位点とする。評価時点 $t$ には、受渡前に確定している $g(t)$ に対応する閾値を適用する。

```math
V_{\text{season-time},\alpha,d,g(t)}
=
\text{VaR}_{\alpha}
\left(\{L_s\mid s\in\mathcal T_{\text{train},d,g(t)}\}\right).
```

365日窓では、1つの季節・6時間帯に含まれる標本は1,080〜1,104コマとなる。未来の価格や混雑は条件選択に使わないが、99%裾に残る観測が約11〜12件となるため、標本分割による推定の不安定さを結果と合わせて評価する。

#### EWMAフィルタード・ヒストリカル法

過去のスパイクと非対称性を経験残差として残しながら、損失の尺度だけを推定窓末の分散へ合わせる。評価日 $d$ の学習損失を時刻順に $L_{d,i}$ とし、添字集合を $\mathcal I_d=\{1,\ldots,n\}$ とする。ここでは $n=17{,}520$ である。学習標本の平均 $\bar L_d$ と中心化損失 $x_{d,i}$ を次で定義する。

```math
\bar L_d
=
\frac{1}{n}\sum_{i\in\mathcal I_d}L_{d,i},
\qquad
x_{d,i}=L_{d,i}-\bar L_d\in\mathbb R.
```

半減期を30日、初期化期間を30日とする。30分コマ数では $h=q=30\times48=1{,}440$ であり、EWMAの減衰率は $\lambda=2^{-1/h}\in(0,1)$ となる。最初の $q$ コマの不偏標本分散を $v_{d,q}\in\mathbb R_{>0}$ とする。

```math
\bar x_{d,q}
=
\frac{1}{q}\sum_{i=1}^{q}x_{d,i},
\qquad
v_{d,q}
=
\frac{1}{q-1}\sum_{i=1}^{q}(x_{d,i}-\bar x_{d,q})^2.
```

標準化残差は次の順序で計算する。

```math
z_{d,i}
=
\frac{x_{d,i}}{\sqrt{v_{d,q}}},
\qquad
1\le i\le q,
```

```math
z_{d,i}
=
\frac{x_{d,i}}{\sqrt{v_{d,i-1}}},
\qquad
v_{d,i}
=
\lambda v_{d,i-1}+(1-\lambda)x_{d,i}^{2},
\qquad
q<i\le n.
```

各 $x_{d,i}$ は $z_{d,i}$ を求めた後に分散へ反映するため、同じコマの損失でそのコマ自身の尺度を調整しない。推定窓末の分散 $v_{d,n}$ へ残差を再尺度化し、シナリオ集合を作る。

```math
\widetilde L_{d,i}
=
\bar L_d+\sqrt{v_{d,n}}z_{d,i},
\qquad
\widetilde{\mathcal L}_d
=
\{\widetilde L_{d,i}\mid i\in\mathcal I_d\}
\subseteq\mathbb R.
```

$V_{\text{EWMA},\alpha,d}$ とExpected Shortfallは、 $\widetilde{\mathcal L}_d$ のnearest-rank分位点と上側平均から求め、評価日の48コマへ同じ値を適用する。平均は365日窓で固定し、EWMAには分散水準への追随だけを担わせる。

主設定の半減期は、月単位の状態変化を表す30日とする。実装は評価期間の成績から半減期を選ぶ処理を持たない。14日・30日・60日の比較は感度分析として結果文書へ記録し、最もよい値を選ぶモデル選択には使わない。

正規モンテカルロ法では、線形損失へ射影した標本平均と標本分散から1変量正規乱数を生成する。多変量正規分布の線形変換は1変量正規分布となるため、因子シナリオを毎日10列生成する場合と同じ損失分布を、少ない計算量で評価できる。乱数列は基準シードと評価日の組に固定し、評価期間の切り出しを変えても同じ日の予測値が変わらないようにしている。

### Kupiec無条件カバレッジ検定

評価数を $N=|\mathcal T_{\text{test}}|\in\mathbb N$ とし、超過数を $x=\sum_t I_{m,\alpha,t}$ とする。期待超過率を $p_0=1-\alpha$ とし、観測超過率を $\hat p=x/N$ とする。Kupiec検定は帰無仮説 $H_0:\hat p=p_0$ に対して次の尤度比統計量を使う。

```math
\text{LR}_{\text{uc}}
=-2\log
\left(
\frac{(1-p_0)^{N-x}p_0^x}
{(1-\hat p)^{N-x}\hat p^x}
\right)
\xrightarrow[]{H_0}
\chi^2_1.
```

この検定は超過頻度だけを評価し、超過が連続して発生するかは扱わない。

### Christoffersen独立性検定

連続する超過指標の遷移数を $n_{ij}\in\mathbb N_0$ とする。ここで $i,j\in\{0,1\}$ は前期と当期の超過状態である。状態別の超過確率と全遷移の超過確率を次で推定する。

```math
\hat\pi_{01}=\frac{n_{01}}{n_{00}+n_{01}},
\qquad
\hat\pi_{11}=\frac{n_{11}}{n_{10}+n_{11}},
\qquad
\hat\pi=\frac{n_{01}+n_{11}}{n_{00}+n_{01}+n_{10}+n_{11}}.
```

独立なベルヌーイ列の尤度を $\mathcal L_0$ とし、1次マルコフ列の尤度を $\mathcal L_1$ とすると、独立性検定は次の統計量を使う。

```math
\text{LR}_{\text{ind}}
=-2\log\left(\frac{\mathcal L_0}{\mathcal L_1}\right)
\xrightarrow[]{H_0}
\chi^2_1.
```

条件付きカバレッジ統計量は $\text{LR}_{\text{cc}}=\text{LR}_{\text{uc}}+\text{LR}_{\text{ind}}$ とし、漸近的に自由度2のカイ二乗分布へ従う。実装は厳密な不等号 $L_t>V_t$ を超過とし、同値を超過へ数えない。

### VaR超過の連続区間と超過幅

30分間隔で連続するVaR超過の極大区間を1つの連続超過区間とする。方式 $m$ と信頼水準 $\alpha$ の区間集合を $\mathcal C_{m,\alpha}$ とし、各区間を $C_k\in\mathcal C_{m,\alpha}$ とする。欠測をまたぐ2つの超過は別区間として扱う。区間数 $K_{m,\alpha}$ 、区間長 $r_k$ 、複数コマ区間に含まれる超過の比率 $q_{m,\alpha}$ は次で表す。

```math
K_{m,\alpha}
=
|\mathcal C_{m,\alpha}|
\in\mathbb N_0,
\qquad
r_k
=
|C_k|
\in\mathbb N.
```

```math
q_{m,\alpha}
=
\frac{
\sum_{C_k\in\mathcal C_{m,\alpha}}
r_k\mathbf 1(r_k>1)
}{
|\mathcal E_{m,\alpha}|
}
\in[0,1].
```

VaRを超えた大きさも、平均と最大値で保存する。

```math
\overline D_{m,\alpha}
=
\frac{1}{|\mathcal E_{m,\alpha}|}
\sum_{t\in\mathcal E_{m,\alpha}}
(L_t-V_{m,\alpha,t}),
\qquad
D^{\max}_{m,\alpha}
=
\max_{t\in\mathcal E_{m,\alpha}}
(L_t-V_{m,\alpha,t}).
```

この診断は、超過が孤立しているか、複数コマにわたって持続するかを記述する。一定の予測閾値を日次または6時間単位で適用することも連続長へ影響するため、潜在レジームの検定とは区別する。

### Expected Shortfallの超過損失診断

方式 $m\in\mathcal M$ と信頼水準 $\alpha$ に対するVaR超過時点の集合を次で定義する。

```math
\mathcal E_{m,\alpha}
=
\{t\in\mathcal T_{\text{test}}\mid I_{m,\alpha,t}=1\}
\subseteq
\mathcal T_{\text{test}}.
```

各時点のExpected Shortfall予測を $E_{m,\alpha,t}\in\mathbb R$ とし、平均ES残差を次で集計する。

```math
\overline R_{m,\alpha}
=
\frac{1}{|\mathcal E_{m,\alpha}|}
\sum_{t\in\mathcal E_{m,\alpha}}
\left(L_t-E_{m,\alpha,t}\right).
```

$\overline R_{m,\alpha}>0$ なら、予測ESがVaR超過時の平均損失を下回っている。この診断は超過損失の規模を比較する記述値である。VaRのカバレッジ誤差と系列依存を分離した有意差検定ではない。

### 条件別診断

季節と時間帯は受渡前に確定するため、条件付きヒストリカル法の予測条件として使用する。エリア価格分離は実現した市場価格から、連系線混雑はOCCTO実績から事後に分類する。東京エリア1 MWh購入については、東京に接続する東北・東京間と東京・中部間を診断対象として設定に記録する。エリア価格分離と実績混雑はVaR予測へ入力せず、超過が集中する状態を特定するためだけに使う。

固定結果は[ローリングVaRバックテスト](../results/risk-backtest-v1.md)に記録している。Expected Shortfallも各予測条件で保存するが、現在の統計検定はVaRだけを対象とする。

## 東京の点予測と購入費の比較

各方式の点予測に365日分の誤差ベクトルを等確率で加える。平均を引かず、偏りと日内の依存を残す。前日値の誤差を使う方式は加法再標本化に相当する。この誤差をRidgeに加える比較と、前日値の誤差にEWMAを適用する比較も行う。初期化は20日、半減期は30日とし、校正後は尺度だけを更新する。価格を0.01〜1,000円/kWhに収める。各コマで1 MWhを購入する場合の48コマの価格合計を1,000倍し、前日分を引いた増加額を円で評価する。実現値をx、最近順位法による閾値をqとし、xとqの差に、xがq以上なら0.95、下回れば−0.05を掛ける。閾値を上回る日だけを超過に数える。
