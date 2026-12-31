# THE SERVED PLAYER - the only place the agent can be configured on Heroku.
#
# The agent reads `System.getProperty("ares.*")` in 121 places and there is not one `@Value` in the codebase, so neither a
# Spring property file nor a Heroku config var can reach it. And the Heroku default web process for Spring Boot is
# `java -Dserver.port=$PORT -jar target/<app>.jar` - it does not expand `$JAVA_OPTS`, so that config var is inert too
# (it carries -Xms256m -Xmx256m -XX:MaxMetaspaceSize=96m; this file deliberately keeps it OUT, so switching the search on
# does not silently change the heap - wire it in here only after checking the dyno size).
#
# The flags below are CHAMPION_C l1527_full_rung_l2070 RUN.json (L2070; L2083 +2.763 pts vs L1527), with model paths repointed inside the slug.
# `models/` in the slug (56 MB, committed) instead of the local bundle.
#
# Check after a deploy, and read it as a pass/fail:
#   heroku logs -n 300 -a expedition-ares | grep -E "SEARCH|POLICY"
# PASS: `[POLICY] models=15 (models/policy)` and `[SEARCH] one-ply on [...], value model models/value_1,... (3 net(s), obs
#       1282, hash bb5a02d3f816b7bb ...)`.
# FAIL: `[SEARCH] OFF` or `[POLICY] no model loaded` - the flags did not reach the JVM, and Test is playing the raw policy.
web: java -Dserver.port=$PORT -Dares.obs.layout=2026-12a -Dares.agent.search=oneply -Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN -Dares.agent.search.symmetric=true -Dares.agent.search.pairs=true -Dares.agent.search.phasePlayout=true -Dares.agent.search.playout=MULLIGAN -Dares.agent.search.junkGate=MULLIGAN -Dares.agent.search.junkMargin=117 -Dares.agent.search.determinize=true -Dares.agent.search.determinizeSamples=1 -Dares.agent.models=models/policy -Dares.agent.valueModel=models/value_1,models/value_2,models/value_3 -Dares.agent.valueModel.phase=models/phase -Dares.agent.valueModel.mulligan=models/mulligan -Dares.agent.sell=false -jar target/ares-expedition-*.jar
