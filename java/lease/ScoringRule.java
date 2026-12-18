package lease;

public interface ScoringRule {
    /** payment: первый платёж графика по базовой ставке. */
    int points(LeaseRequest request, Vehicle vehicle, long payment);
}
