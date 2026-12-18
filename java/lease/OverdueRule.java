package lease;

public final class OverdueRule implements ScoringRule {
    @Override
    public int points(LeaseRequest request, Vehicle vehicle, long payment) {
        return switch (request.overdueCount()) {
            case 0 -> 10;
            case 1 -> 4;
            default -> 0;
        };
    }
}
