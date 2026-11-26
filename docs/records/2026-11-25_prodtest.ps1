param()
# The PRODUCT configuration test: the champion's full search (13 types, pairs, phasePlayout, playout, junkGate) is the
# only configuration that produces product numbers. Two value ensembles x two policies, 500 games each.
$cp = "target\classes;" + (Get-Content target\cp.txt -Raw).Trim()
$old = "D:/ares/runs/value/v_1118-2332_17_s1,D:/ares/runs/value/v_1118-2332_17_s2,D:/ares/runs/value/v_1118-2332_17_s3"
$margin = "D:/ares/runs/value/v20k_margin_s1,D:/ares/runs/value/v20k_margin_s2,D:/ares/runs/value/v20k_margin_s3"
$full = @("-Xmx16g", "-XX:+HeapDumpOnOutOfMemoryError", "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true",
          "-Dares.agent.search.pairs=true", "-Dares.agent.search.phasePlayout=true", "-Dares.agent.search.playout=MULLIGAN",
          "-Dares.agent.search.junkGate=MULLIGAN", "-Dares.agent.search.junkMargin=50",
          "-Dares.agent.valueModel.phase=D:/ares/runs/value/v_1118-0058_13_s1",
          "-Dares.agent.valueModel.mulligan=D:/ares/runs/value/v_1119_hand",
          "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
          "-Dares.nn.model=D:/ares/runs/network3/net_sp_it2.zip")
$cases = @(
    @("junk1_old", "D:/ares/models/agent_junk1", $old),
    @("junk1_margin", "D:/ares/models/agent_junk1", $margin),
    @("champ_margin", "D:/ares/runs/policy/1120_clean5000", $margin)
)
foreach ($c in $cases) {
    $name = $c[0]; $models = $c[1]; $ens = $c[2]
    "=== $name"
    $r = java ($full + @("-Dares.agent.models=$models", "-Dares.agent.valueModel=$ens", "-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "compare", "--a", "AGENT", "--b", "NETWORK", "--games", "500", "--concurrency", "8", "--out", "D:/ares/tmp/prod_$name.json")) 2>&1 | Select-String "RESULT" | Select-Object -Last 1
    "[$name] $($r.Line)"
}
