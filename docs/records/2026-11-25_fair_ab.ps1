param()
# Fairness A/B: the product search with the real deck order (peek) against the determinized afterstate. Same policy, same
# critic, same triple; the only flag is -Dares.agent.search.determinize.
$cp = "target\classes;" + (Get-Content target\cp.txt -Raw).Trim()
$margin = "D:/ares/runs/value/v20k_margin_s1,D:/ares/runs/value/v20k_margin_s2,D:/ares/runs/value/v20k_margin_s3"
$base = @("-Xmx16g", "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true", "-Dares.agent.search.pairs=true",
          "-Dares.agent.search.phasePlayout=true", "-Dares.agent.search.playout=MULLIGAN",
          "-Dares.agent.search.junkGate=MULLIGAN", "-Dares.agent.search.junkMargin=50",
          "-Dares.agent.valueModel.phase=D:/ares/runs/value/v_1118-0058_13_s1",
          "-Dares.agent.valueModel.mulligan=D:/ares/runs/value/v_1119_hand",
          "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
          "-Dares.nn.model=D:/ares/runs/network3/net_sp_it2.zip",
          "-Dares.agent.models=D:/ares/runs/policy/1120_clean5000", "-Dares.agent.valueModel=$margin")
foreach ($mode in @("peek", "determinized")) {
    $extra = if ($mode -eq "determinized") { @("-Dares.agent.search.determinize=true") } else { @() }
    $r = java ($base + $extra + @("-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "compare", "--a", "AGENT", "--b", "NETWORK", "--games", "1000", "--concurrency", "8", "--out", "D:/ares/tmp/fair_$mode.json")) 2>&1 | Select-String "RESULT" | Select-Object -Last 1
    "[$mode] $($r.Line)"
}
