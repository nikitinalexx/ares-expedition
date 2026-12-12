package com.terraforming.ares.selfplay;

import com.terraforming.ares.services.agent.DecisionType;
import org.junit.jupiter.api.Test;

import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The PhaseGap arithmetic and its anti-self-confirmation guard. The gap is the whole verdict of the PICK_PHASE line,
 * so its summary must be tested without a game: a sign error, a wrong denominator or an overlapping seed would decide
 * the direction wrongly.
 */
class PhaseGapTest {

    private static PhaseGap.Row row(int game, int turn, int onePly, int tree, double gap, double control) {
        return new PhaseGap.Row(game, turn, "p", onePly, tree, gap, control);
    }

    @Test
    void theSummaryCountsDivergenceAndTheMeans() {
        List<PhaseGap.Row> rows = List.of(
                row(1, 3, 2, 3, 0.10, 0.00),
                row(1, 4, 1, 1, -0.05, -0.01),
                row(2, 5, 4, 2, 0.20, 0.02));
        PhaseGap.Report report = PhaseGap.summarize(rows, 2, Path.of("x.json"));
        assertEquals(3, report.states());
        assertEquals(2, report.games());
        assertEquals(2 / 3.0, report.divergence(), 1e-12, "two of three states have different picks");
        assertEquals(0.25 / 3, report.meanGap(), 1e-12);
        assertEquals(0.01 / 3, report.meanControl(), 1e-12);
        assertEquals(1 / 3.0, report.controlZeroShare(), 1e-12, "one of three controls is exactly zero");
        assertEquals(0.1258305739, report.sdGap(), 1e-6);
        assertEquals(0.1258305739 / Math.sqrt(3), report.seGap(), 1e-6);
    }

    @Test
    void anEmptyRunIsZeroNotNaN() {
        PhaseGap.Report report = PhaseGap.summarize(List.of(), 7, Path.of("x.json"));
        assertEquals(0, report.states());
        assertEquals(0.0, report.divergence());
        assertEquals(0.0, report.meanGap());
        assertEquals(0.0, report.meanControl());
        assertEquals(0.0, report.controlZeroShare());
        assertFalse(Double.isNaN(report.sdGap()));
        assertFalse(Double.isNaN(report.seGap()));
    }

    @Test
    void oneStateHasNoSpreadButStillHasAMean() {
        PhaseGap.Report report = PhaseGap.summarize(List.of(row(1, 1, 2, 3, 0.4, 0.0)), 1, Path.of("x.json"));
        assertEquals(1.0, report.divergence());
        assertEquals(0.4, report.meanGap(), 1e-12);
        assertEquals(0.0, report.sdGap());
        assertEquals(0.0, report.seGap());
        assertEquals(1.0, report.controlZeroShare());
    }

    @Test
    void anEvaluationSeedInsideTheAllocationWindowIsRejected() {
        assertThrows(IllegalStateException.class, () -> PhaseGap.requireDisjoint(120L, 100L, 32));
        assertThrows(IllegalStateException.class, () -> PhaseGap.requireDisjoint(100L, 100L, 32));
        assertThrows(IllegalStateException.class, () -> PhaseGap.requireDisjoint(131L, 100L, 32));
    }

    @Test
    void anEvaluationSeedOutsideTheAllocationWindowPasses() {
        PhaseGap.requireDisjoint(99L, 100L, 32);
        PhaseGap.requireDisjoint(132L, 100L, 32);
    }

    @Test
    void theCaptureGateRespectsTheTypeTheMenuAndBothCaps() {
        assertTrue(PhaseGap.shouldCapture(DecisionType.PICK_PHASE, 5, 0, 200, 0, 5));
        assertFalse(PhaseGap.shouldCapture(DecisionType.BUILD_CARD, 5, 0, 200, 0, 5), "only phase menus");
        assertFalse(PhaseGap.shouldCapture(DecisionType.PICK_PHASE, 2, 0, 200, 0, 5), "a 2-way menu has no phase choice");
        assertFalse(PhaseGap.shouldCapture(DecisionType.PICK_PHASE, 5, 200, 200, 0, 5), "the total cap");
        assertFalse(PhaseGap.shouldCapture(DecisionType.PICK_PHASE, 5, 0, 200, 5, 5),
                "the per-game cap keeps one game from supplying the whole sample");
    }
}
