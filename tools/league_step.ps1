# One league step, end to end, with the pre-registered instruments of docs/archive/LEAGUE.md.
#
# Order (each piece exists for a reason that a night taught us):
#   1. pack the step's corpus and keep it          - corpora are evidence (owner 25/11)
#   2. build a CANDIDATE battery from the same corpus - the instrument must read the states the step was trained on
#   3. teacher agreement BEFORE                    - the precise signal (ml/agree.py, noise 0.007-0.028 on big menus)
#   4. per-decision GAE from the deployment critic
#   5. clipped PPO warm-started from the base
#   6. teacher agreement AFTER on the same battery  - did the policy move toward the search?
#   7. the deployed player, 2000 games vs NETWORK   - a guard, not a verdict (LEAGUE.md section 2)
#   8. one CSV row: the step is judged by the agreement delta, the win rate is plotted
#
#   powershell -NoProfile -File tools/league_step.ps1 -Tag league1 -Data C:/ares/data/league1_20k -Base D:/ares/runs/policy/five_1126_it1
param(
    [Parameter(Mandatory = $true)][string]$Tag,
    [Parameter(Mandatory = $true)][string]$Data,
    [Parameter(Mandatory = $true)][string]$Base,
    [string]$Value = "D:/ares/runs/value/v_masked_s1,D:/ares/runs/value/v_masked_s2,D:/ares/runs/value/v_masked_s3",
    [string]$Phase = "D:/ares/runs/value/v_1118-0058_13_s1",
    [string]$Mulligan = "D:/ares/runs/value/v_1119_hand",
    [double]$BehaviourTemperature = 1.0,
    [int]$EvalGames = 2000,
    # instrument C: 4000 games, because the measured noise of a 2000-game number is +-2.5 points (LEAGUE.md instrument A).
    [int]$H2hGames = 4000,
    [int]$BatteryChunks = 2,
    [string]$Types = "BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
    # Deleting the raw corpus is right for a freshly generated one; a smoke test or a corpus used as a battery source must
    # survive (27/11: the first smoke deleted the corpus it was reading).
    [switch]$KeepRaw
)

$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $pack = "D:/ares/pack/$Tag"
    $battery = "D:/ares/pack/${Tag}_battery"
    $bundle = "D:/ares/tmp/${Tag}_bundle"
    $csv = "D:/ares/tmp/league.csv"
    $cp = "target\classes;" + (Get-Content target\cp.txt -Raw).Trim()
    if (-not (Test-Path $csv)) {
        "time,step,base,new,agree_before,agree_after,agree_delta,policy_h2h_base,deployed_vs_network,sanity_vs_random,kept" | Set-Content $csv -Encoding ASCII
    }

    # 1) evidence
    py -3 ml/pack_dataset.py --data $Data --out $pack --candidates 2>&1 | Select-String 'obsGiB|seconds' | ForEach-Object { "[$Tag] pack: " + $_.Line.Trim() }

    # 2) battery with candidates, from the same corpus (small: a couple of chunks per type)
    py -3 ml/pack_dataset.py --data $Data --out $battery --candidates --limit-chunks $BatteryChunks 2>&1 |
        Select-String 'obsGiB|seconds' | ForEach-Object { "[$Tag] battery: " + $_.Line.Trim() }

    # 3) agreement before
    $before = "D:/ares/tmp/${Tag}_agree_before.json"
    py -3 ml/agree.py --pack $battery --models $Base --types $Types --out $before 2>&1 | Select-Object -Last 14 | ForEach-Object { "[$Tag] before: " + $_ }

    # 4) GAE  (reads the RAW corpus - it has no packed path)
    $gae = "D:/ares/tmp/${Tag}_gae.npz"
    py -3 ml/gae.py --data $Data --value $Value --out $gae --target margin 2>&1 |
        Select-String 'advantage mean' | ForEach-Object { "[$Tag] gae: " + $_.Line.Trim() }

    # 4b) drop the raw corpus: the pack above is the evidence and the training source. A 20k raw corpus is ~36 GB and the
    #     trainer would load it into RAM; the packed path is lazy (real candidate bytes per batch).
    if (-not $KeepRaw) { Remove-Item -Recurse -Force $Data -ErrorAction SilentlyContinue }

    # 5) PPO, from the pack, dropping the league member's rows (seat 3) so the new policy does not copy the old checkpoint
    Remove-Item -Recurse -Force $bundle -ErrorAction SilentlyContinue
    py -3 ml/train_policy_ce.py --packed $pack --out $bundle --prev $Base --objective ppo --gae $gae --drop-seat 3 `
        --behaviour-temperature $BehaviourTemperature --ppo-clip 0.2 --adv-normalize --adv-target margin `
        --epochs 2 --lr-per-type "BUILD_CARD:1e-5,DRAFT_CARDS:1e-5,PICK_PHASE:1e-6,MULLIGAN:1e-5" 2>&1 |
        Tee-Object -FilePath "D:/ares/tmp/${Tag}_train.log" | Select-String 'epoch|KL|entropy' | Select-Object -Last 6 | ForEach-Object { "[$Tag] train: " + $_.Line }
    if (-not (Test-Path $bundle)) { "[$Tag] the trainer produced no bundle - stopping"; return }

    # 6) agreement after, on the SAME battery
    $after = "D:/ares/tmp/${Tag}_agree_after.json"
    py -3 ml/agree.py --pack $battery --models $bundle --types $Types --out $after 2>&1 | Select-Object -Last 14 | ForEach-Object { "[$Tag] after: " + $_ }

    # 7) the delta per type - the step's verdict lives here, not in the win rate
    $delta = py -3 -c @"
import json,sys
b=json.load(open(r'$before')); a=json.load(open(r'$after'))
names=list(a.keys())
tot_b=tot_a=n=0
for t in names:
    vb=list(b.get(t,{}).values()); va=list(a.get(t,{}).values())
    if not vb or not va: continue
    rb, ra = vb[0]['rows'], va[0]['rows']
    tb, ta = vb[0]['top1'], va[0]['top1']
    if rb<200 or ra<200: continue
    print('%-22s %6.3f -> %6.3f  (%+.3f, rows %d)' % (t, tb, ta, ta-tb, ra))
    tot_b+=tb*rb; tot_a+=ta*ra; n+=ra
if n: print('WEIGHTED %.4f -> %.4f (%+.4f)' % (tot_b/n, tot_a/n, (tot_a-tot_b)/n))
"@
    $delta | ForEach-Object { "[$Tag] delta: $_" }
    $weighted = ($delta | Select-String 'WEIGHTED' | Select-Object -Last 1).Line

    # 7b) CRITIC-FREE head-to-head: the two policies play each other with the search OFF. No critic, no ruler bias - the
    #     only instrument that answers "did the policy itself get stronger" (LEAGUE.md instrument C). aScore is the BASE's
    #     score, so below 0.5 means the new policy is stronger.
    $h2hLog = "D:/ares/tmp/${Tag}_h2h.log"
    java @("-Xmx12g", "-Dares.agent.models=$Base", "-Dares.agent.models2=$bundle", "-cp", $cp,
        "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "compare", "--a", "AGENT", "--b", "AGENT_V2",
        "--games", "$H2hGames", "--concurrency", "8", "--out", "D:/ares/tmp/${Tag}_h2h.json") 2>&1 |
        Select-String 'RESULT' | ForEach-Object { $_.Line } | Set-Content $h2hLog
    $h2h = 0.5
    $h2hLine = (Select-String -Path $h2hLog -Pattern 'aScore=' | Select-Object -Last 1).Line
    if ($h2hLine -and $h2hLine -match 'aScore=([0-9.]+)') { $h2h = [double]$Matches[1] }
    "[$Tag] policy-only head-to-head: base $h2h vs new $([Math]::Round(1-$h2h,4)) (below 0.5 means the new policy is stronger)"

    # 8) the guard
    $evalLog = "D:/ares/tmp/${Tag}_eval.log"
    java @("-Xmx16g", "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true", "-Dares.agent.search.pairs=true",
        "-Dares.agent.search.phasePlayout=true", "-Dares.agent.search.playout=MULLIGAN", "-Dares.agent.search.junkGate=MULLIGAN",
        "-Dares.agent.search.junkMargin=50", "-Dares.agent.search.determinize=true", "-Dares.agent.search.determinizeSamples=1",
        "-Dares.agent.valueModel.phase=$Phase", "-Dares.agent.valueModel.mulligan=$Mulligan",
        "-Dares.agent.search.types=$Types", "-Dares.agent.valueModel=$Value", "-Dares.agent.models=$bundle",
        "-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "compare", "--a", "AGENT", "--b", "NETWORK",
        "--games", "$EvalGames", "--concurrency", "8", "--out", "D:/ares/tmp/${Tag}_eval.json") 2>&1 |
        Select-String 'RESULT' | ForEach-Object { $_.Line } | Set-Content $evalLog
    $score = 0.0
    $line = (Select-String -Path $evalLog -Pattern 'aScore=' | Select-Object -Last 1).Line
    if ($line -and $line -match 'aScore=([0-9.]+)') { $score = [double]$Matches[1] }

    # sanity: a bundle that cannot beat RANDOM is broken, not weak
    $sanLog = "D:/ares/tmp/${Tag}_sanity.log"
    java @("-Xmx12g", "-Dares.agent.search=oneply", "-Dares.agent.search.determinize=true",
        "-Dares.agent.valueModel.phase=$Phase", "-Dares.agent.valueModel.mulligan=$Mulligan",
        "-Dares.agent.search.types=$Types", "-Dares.agent.valueModel=$Value", "-Dares.agent.models=$bundle",
        "-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "compare", "--a", "AGENT", "--b", "RANDOM",
        "--games", "300", "--concurrency", "8", "--out", "D:/ares/tmp/${Tag}_sanity.json") 2>&1 |
        Select-String 'RESULT' | ForEach-Object { $_.Line } | Set-Content $sanLog
    $sanity = 0.0
    $sanLine = (Select-String -Path $sanLog -Pattern 'aScore=' | Select-Object -Last 1).Line
    if ($sanLine -and $sanLine -match 'aScore=([0-9.]+)') { $sanity = [double]$Matches[1] }

    "[$Tag] deployed vs NETWORK: $score (guard only); sanity vs RANDOM: $sanity"
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm'),$Tag,$Base,$bundle,$weighted,,$h2h,$score,$sanity,$($sanity -ge 0.85)" | Add-Content $csv
}
finally {
    Pop-Location
}
