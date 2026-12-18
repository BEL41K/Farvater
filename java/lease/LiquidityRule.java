package lease;

public final class LiquidityRule implements ScoringRule {
    @Override
    public int points(LeaseRequest request, Vehicle vehicle, long payment) {
        return vehicle.liquidity() * 3;
    }
}
