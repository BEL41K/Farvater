package lease;

/** Годовые платежи в процентах от выручки. */
public final class LoadRule implements ScoringRule {
    @Override
    public int points(LeaseRequest request, Vehicle vehicle, long payment) {
        long load = payment * 12 * 100 / request.annualRevenue();
        if (load <= 10) {
            return 30;
        }
        if (load <= 20) {
            return 22;
        }
        return load <= 35 ? 12 : 0;
    }
}
