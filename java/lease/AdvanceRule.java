package lease;

public final class AdvanceRule implements ScoringRule {
    @Override
    public int points(LeaseRequest request, Vehicle vehicle, long payment) {
        return Math.min(request.advancePct(), 40) * 25 / 40;
    }
}
