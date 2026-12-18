package lease;

public record LeaseRequest(long id, long vehicleId, String category, long price, int advancePct, int term,
                           String scheduleType, int yearsActive, long annualRevenue, int overdueCount) {
}
