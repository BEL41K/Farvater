package lease;

public final class BusinessAgeRule implements ScoringRule {
    @Override
    public int points(LeaseRequest request, Vehicle vehicle, long payment) {
        return Math.min(request.yearsActive(), 10) * 2;
    }
}
