package lease;

import java.util.List;

public final class ScoringEngine {
    private final List<ScoringRule> rules = List.of(
            new AdvanceRule(), new BusinessAgeRule(), new LoadRule(), new LiquidityRule(), new OverdueRule());

    public int score(LeaseRequest request, Vehicle vehicle, long payment) {
        int total = 0;
        for (ScoringRule rule : rules) {
            total += rule.points(request, vehicle, payment);
        }
        return total;
    }
}
