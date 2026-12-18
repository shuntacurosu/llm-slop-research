[slop-verify] 直前の /code-review の指摘 8 件を、実行できる検証役が検証しました（検証基準: 検証基準 v0.4、19.2 分、3.35 USD）。
「証明された Important」と「Important（実害未証明・実行環境）」は直す対象です。
「未証明・契約不明」は、自分で直すか見送るかを決めず、利用者に判断を求めてください（未証明は、誤りの証拠ではありません）。
「Nit」は見送ってよく、根拠を見送る理由（Review notes）に使えます。

## 未証明・契約不明（人の判断が必要）
- #1 src/sionna/phy/channel/utils.py:1147（L3、事象: reproduced、実害: conditional、契約不明） — drop_uts_in_sector can place UTs outside the hexagonal cell and raises no error.
  根拠: Reproduced through the public drop_uts_in_sector and gen_single_sector_topology(_interferers): min=60, isd=100 put 100% of UTs outside the cell, and the satisfiable min=55 put 81% outside. Adding the check makes it raise (control). Defaults never reach this. Whether min>isd/2 is valid input is not documented, so Important if valid, otherwise Nit.
- #2 src/sionna/phy/channel/utils.py:1139（L2、事象: reproduced、実害: conditional、契約不明） — This PR now documents the set_3gpp_scenario_parameters min_bs_ut_dist output as a 2D distance.
  根拠: With heights, the UMa value 35 gives a 2D minimum of 25.94 m (theory 25.937); the control without heights gives 35.00 m. Library paths never pass heights, and drop_uts_in_sector is self-consistent as 3D on its own. It matters only if a user feeds the 2D value with heights, which is not documented anywhere.

## Nit（見送ってよい）
- #3 src/sionna/sys/topology.py:805（L2、事象: reproduced、実害: none） — The rewritten docstring promises a 'half the inter-site distance' ValueError when min_bs_ut_dist is too large.
  根拠: (1,5,30.0) gets the min<=max message, and passing max explicitly gives the half-ISD message (control). It is still a ValueError, and the message matches the documented max default (cell_radius). Only the wording is confusing, the setting cannot be satisfied anyway, and HEAD~1 behaves the same.
- #4 src/sionna/sys/topology.py:812（L2、事象: reproduced、実害: conditional） — This changes the meaning of the public HexGrid.call and gen_hexgrid_topology min_bs_ut_dist/max_bs_ut_dist from 3D (v2.1.0 and upstream Sionna) to 2D, with no warning or changelog.
  根拠: Compared with HEAD~1: (27.0, UT height 1.5) went from OK to ValueError, and UMa with max=80 moved the 2D max from 76.47 to 80.00 m and the 2D min from 25.95 to 35.01 m. This is the intended switch to 2D and the docstrings say so; there is no warning or CHANGELOG, and the PR description was not checked.
- #5 src/sionna/phy/channel/utils.py:1755（L1、事象: reproduced、実害: none） — The parameter docs are now inconsistent.
  根拠: Lines 1106, 1486, 1755 and 1970 still say only 'Minimum BS-UT distance [m]'. In the library path the value is used as 2D (no heights, exp2 control). The 3D handling applies only when drop_uts_in_sector gets heights. Docs only.
- #6 src/sionna/sys/topology.py:1156（L1、事象: reproduced、実害: none） — The new min_bs_ut_dist docstring lists defaults only for UMi (10 m) and UMa (35 m), citing Table 7.2-1 and TR 36.873.
  根拠: The RMa default (35 m, utils.py:1355) is missing from both docstrings. The claim that the 2D/3D meaning is unclear is wrong, because the param doc says 2D for every scenario. The spec table contents were not checked.
- #7 test/unit/sys/test_topology.py:364（L2、事象: reproduced、実害: none） — The rewrite drops test coverage.
  根拠: Three mutants (ignore max, drop the tensor conversion, collapse heights) each pass 130 tests, and the import path confirms the mutant code ran. The positive-control mutant fails 8 tests. rma was missing in HEAD~1 too, so that part is a gap, not a drop.
- #8 doc/source/phy/phy.bib:427（L1、事象: reproduced、実害: none） — The new TR36873V1270 entry has no url field, unlike the neighboring 3GPP TR entries (TR38901V160100 and TR38901V1920), so the rendered reference has no link.
  根拠: The url is missing (the neighbouring TR38901 entries have one). pybtex/sphinx are not installed, so the rendering could not be checked. 3 of the 60 entries have no url. Cosmetic only.

## 検証中に見つかった別の問題
- #9 src/sionna/phy/channel/utils.py:1038（L2、事象: reproduced、実害: conditional、契約不明、重要度: Nit（未証明・契約不明））
  根拠: Same cause as #1, but for isd/2<min<=~0.525*isd UTs stay inside the cell while the distribution is not uniform by area: KS D=0.141 and 0.575 at min=51 and 52, against a 99% critical value of 0.0036 (N=200000); the controls at min=35 and 50 give D<=0.0019. Important if valid input, otherwise Nit.

検証の記録: D:/Workspace/tmp/slop-verify-runs/20261218-145750-1af9/report.md
