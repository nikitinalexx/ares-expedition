# OpenAI-Five-like loop, corrected for what the 25-26/11 measurements taught.
#
# What the old loop got wrong (each point cost a night):
#   * it generated the corpus with the POLICY (search off) - "PPO trained on search-free data does not transfer" was the
#     measured consequence; the corpus must be the deployment distribution, i.e. the search picking the actions;
#   * it generated with the peeking search (no `determinize`), so the corpus was the peeking player's, not the honest one;
#   * it never measured action coverage, so a menu could shrink to one option without anyone noticing (AGENTS.md).
#
# One iteration: deployment-corpus with guided exploration -> per-decision GAE from the deployment critic -> clipped PPO
# from the previous policy -> evaluate the DEPLOYED player (search on) against NETWORK -> keep only a non-regression.
#
#   powershell -NoProfile -File tools/ppo_loop.ps1 -Games 6000 -Iterations 6
param(
    [string]$Base = "D:/ares/runs/policy/1120_clean5000",
    [string]$Value = "D:/ares/runs/value/v_masked_s1,D:/ares/runs/value/v_masked_s2,D:/ares/runs/value/v_masked_s3",
    [string]$Phase = "D:/ares/runs/value/v_1118-0058_13_s1",
    [string]$Mulligan = "D:/ares/runs/value/v_1119_hand",
    [int]$Games = 6000,
    [int]$EvalGames = 2000,
    [int]$Iterations = 6,
    [double]$Explore = 0.25,
    [double]$GuidedTemperature = 1.0,
    [string]$Tag = "five",
    # the deployed level of the starting bundle (masked honest trio, 2000 games). A step is kept only if it does not drop
    # more than Tolerance below the CURRENT base, so a bad update cannot be "kept" just because it still beats RANDOM.
    [double]$BaseScore = 0.489,
    [double]$Tolerance = 0.015,
    # rows kept per decision type per game: 24 MB per game-row means the data diet is a real design choice. More games
    # with fewer rows each buys independent trajectories instead of correlated rows from the same game.
    [int]$RowsPerType = 32,
    # "ppo" = advantage-weighted on the choices the search made; "ce" = plain imitation of the search (Expert Iteration).
    [ValidateSet("ppo", "ce")][string]$Objective = "ppo",
    # The league (PLAN.md phase 2): whom the current policy plays while generating. Pure self-play sees only itself, so
    # the corpus never contains a position produced by a different style; the benchmark (NETWORK) is out of distribution
    # by construction. A mix is the cheapest league: self-play keeps the policy coherent, NETWORK and RANDOM add states
    # that must not lose.
    [string]$OpponentMix = "AGENT:AGENT:1",
    [double]$MinScoreVsNetwork = 0.0
)

$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
$cp = "target\classes;" + (Get-Content target\cp.txt -Raw).Trim()
$types = "BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN"
$log = "D:/ares/tmp/ppo_loop.csv"
if (-not (Test-Path $log)) { "time,iter,base,new,gen_games,gen_rows,gae_A_mean,gae_A_std,deployed_vs_network,sanity_vs_random,kept" | Set-Content $log -Encoding ASCII }

# the deployment configuration: the only one whose numbers are product numbers (docs/METHOD.md 16)
$deploy = @(
    "-Xmx16g",
    "-Dares.agent.search=oneply",
    "-Dares.agent.search.symmetric=true",
    "-Dares.agent.search.pairs=true",
    "-Dares.agent.search.phasePlayout=true",
    "-Dares.agent.search.playout=MULLIGAN",
    "-Dares.agent.search.junkGate=MULLIGAN",
    "-Dares.agent.search.junkMargin=50",
    "-Dares.agent.search.determinize=true",          # honest: deck, hand, corporations AND oceans (1dd52ea)
    "-Dares.agent.search.determinizeSamples=1",
    "-Dares.agent.valueModel.phase=$Phase",
    "-Dares.agent.valueModel.mulligan=$Mulligan",
    "-Dares.agent.search.types=$types",
    "-Dares.agent.valueModel=$Value"
)

$current = $Base
for ($i = 1; $i -le $Iterations; $i++) {
    $id = "$Tag$(Get-Date -Format 'MMdd_HHmm')_$i"
    $data = "C:/ares/data/$id"
    Remove-Item -Recurse -Force $data -ErrorAction SilentlyContinue

    # 1) deployment corpus with exploration. guided = softmax over the SEARCH's scores (root noise), uniform elsewhere.
    $genArgs = $deploy + @(
        "-Dares.agent.models=$current",
        "-Dares.agent.explore=BUILD_CARD:$Explore,DRAFT_CARDS:$Explore,PICK_PHASE:$Explore,MULLIGAN:0.3",
        "-Dares.agent.explore.guided=BUILD_CARD:$GuidedTemperature,DRAFT_CARDS:$GuidedTemperature",
        "-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "play", "--matchups", $OpponentMix, "--games", "$Games", "--threads", "8",
        "--games-per-chunk", "5000", "--max-rows-per-game-type", "$RowsPerType", "--out", $data)
    $gen = java @genArgs 2>&1 | Select-String '"stoppedReason"|Exception' | Select-Object -Last 1
    "[$id] gen: $($gen.Line)"
    if (-not (Test-Path $data)) { "[$id] generation produced nothing - stopping"; break }

    # Disk reserves (AGENTS.md): a full-row corpus is ~24 MB per game, so check before paying for it. The corpus is
    # deleted after training - it is reproducible from the policy + flags, and four of them do not fit on any disk here.
    $freeGb = (Get-PSDrive C).Free / 1GB
    if ($freeGb -lt 40) { "[$id] only $([Math]::Round($freeGb,1)) GB free on C: - stopping before generation"; break }

    # 2) per-decision GAE from the deployment critic
    $gae = "D:/ares/tmp/${id}_gae.npz"
    $ga = py -3 ml/gae.py --data $data --value $Value --out $gae --target margin 2>&1 | Select-String 'advantage mean' | ForEach-Object { $_.Line }
    "[$id] gae: $ga"

    # 3) the policy update, warm-started from the previous policy: PPO (advantage-weighted) or CE (plain Expert Iteration)
    $new = "D:/ares/tmp/${id}_bundle"
    Remove-Item -Recurse -Force $new -ErrorAction SilentlyContinue
    $trainArgs = @("ml/train_policy_ce.py", "--data", $data, "--out", $new, "--prev", $current,
        "--objective", $Objective, "--behaviour-temperature", $GuidedTemperature,
        "--epochs", "2", "--lr-per-type", "BUILD_CARD:1e-5,DRAFT_CARDS:1e-5,PICK_PHASE:1e-6,MULLIGAN:1e-5")
    if ($Objective -eq "ppo") {
        $trainArgs += @("--gae", $gae, "--ppo-clip", "0.2", "--adv-normalize", "--adv-target", "margin")
    }
    $ppo = py -3 @trainArgs 2>&1 | Tee-Object -FilePath "D:/ares/tmp/${id}_train.log" |
        Select-String 'epoch|KL|entropy|saved' | Select-Object -Last 4 | ForEach-Object { $_.Line }
    "[$id] train($Objective): $($ppo -join ' | ')"
    if (-not (Test-Path $new)) { "[$id] the policy trainer produced no bundle - stopping"; break }
    # Corpora are evidence (owner, 25/11): pack the step's corpus and drop the raw chunks, so a later one-variable run
    # (lr sweep, objective comparison) can use the SAME data instead of regenerating it and confounding the attribution.
    $pack = "D:/ares/pack/$id"
    Remove-Item -Recurse -Force $pack -ErrorAction SilentlyContinue
    py -3 ml/pack_dataset.py --data $data --out $pack 2>&1 | Select-String 'obsGiB|seconds' | ForEach-Object { $_.Line.Trim() } | ForEach-Object { "[$id] pack: $_" }
    if (Test-Path (Join-Path $pack "manifest.json")) { Remove-Item -Recurse -Force $data -ErrorAction SilentlyContinue }
    else { "[$id] packing failed - keeping the raw corpus" }

    # 4) the deployed player, measured the only way that counts
    $evalLog = "D:/ares/tmp/${id}_eval.log"
    java @($deploy + @("-Dares.agent.models=$new", "-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain",
            "--mode", "compare", "--a", "AGENT", "--b", "NETWORK", "--games", "$EvalGames", "--concurrency", "8",
            "--out", "D:/ares/tmp/${id}_eval.json")) 2>&1 | Select-String 'RESULT|CONFIG' | ForEach-Object { $_.Line } | Set-Content $evalLog
    $score = 0.0
    $resLine = (Select-String -Path $evalLog -Pattern 'aScore=' | Select-Object -Last 1).Line
    if ($resLine -and $resLine -match 'aScore=([0-9.]+)') { $score = [double]$Matches[1] }
    "[$id] deployed vs NETWORK: $score"

    # 5) sanity - a bundle that cannot beat RANDOM is broken, not weak
    $sanLog = "D:/ares/tmp/${id}_sanity.log"
    java @($deploy + @("-Dares.agent.models=$new", "-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain",
            "--mode", "compare", "--a", "AGENT", "--b", "RANDOM", "--games", "300", "--concurrency", "8",
            "--out", "D:/ares/tmp/${id}_sanity.json")) 2>&1 | Select-String 'RESULT' | ForEach-Object { $_.Line } | Set-Content $sanLog
    $sanity = 0.0
    $sanLine = (Select-String -Path $sanLog -Pattern 'aScore=' | Select-Object -Last 1).Line
    if ($sanLine -and $sanLine -match 'aScore=([0-9.]+)') { $sanity = [double]$Matches[1] }
    "[$id] sanity vs RANDOM: $sanity"

    $kept = ($sanity -ge 0.85) -and ($score -ge ($BaseScore - $Tolerance))
    if ($kept) { $current = $new; $BaseScore = $score }
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm'),$i,$current,$new,$Games,,$ga,$score,$sanity,$kept" | Add-Content $log
    "[$id] kept=$kept (base now $current)"
}
Pop-Location
