package lease;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.TreeMap;

/** Жадное распределение лимита по приоритету. Решения возвращаются в порядке id. */
public final class FundingAllocator {
    private static final long MIN_PRICE = 100_000;
    private static final long MAX_MONEY = 1_000_000_000_000_000L;
    private static final int MAX_RATE_BP = 100_000;

    private record Candidate(LeaseRequest request, Vehicle vehicle, int score, long financed) {
    }

    private final ScoringEngine engine = new ScoringEngine();

    public List<Decision> allocate(List<LeaseRequest> requests, Map<Long, Integer> stock,
                                   long fundLimit, int baseRateBp) {
        check(fundLimit, "fund_limit", 0, MAX_MONEY);
        check(baseRateBp, "base_rate_bp", 1, MAX_RATE_BP);
        stock.forEach((id, count) -> check(count, "stock[" + id + "]", 0, 1_000_000_000));

        Map<Long, Decision> decisions = new HashMap<>();
        PriorityQueue<Candidate> queue = new PriorityQueue<>(
                Comparator.<Candidate>comparingInt(c -> -c.score())
                        .thenComparingLong(Candidate::financed)
                        .thenComparingLong(c -> c.request().id()));

        for (LeaseRequest r : requests) {
            check(r);
            Vehicle vehicle = VehicleFactory.create(r.category(), r.price());
            long financed = vehicle.financed(r.advancePct());
            long payment = schedule(r, financed, vehicle.buyout(), baseRateBp).get(0).payment();
            int score = engine.score(r, vehicle, payment);
            Grade grade = Grade.of(score);
            Decision rejected = new Decision(r.id(), Status.REJECTED, score, grade, 0,
                    financed, vehicle.buyout(), 0, 0);
            if (decisions.put(r.id(), rejected) != null) {
                throw new IllegalArgumentException("Повторяющийся номер заявки: " + r.id());
            }
            if (grade != Grade.D) {
                queue.add(new Candidate(r, vehicle, score, financed));
            }
        }

        long left = fundLimit;
        Map<Long, Integer> remaining = new HashMap<>(stock);
        while (!queue.isEmpty()) {
            Candidate c = queue.poll();
            LeaseRequest r = c.request();
            Grade grade = Grade.of(c.score());
            int rate = baseRateBp + grade.markupBp();
            List<PaymentSchedule.Row> rows = schedule(r, c.financed(), c.vehicle().buyout(), rate);
            long totalInterest = 0;
            for (PaymentSchedule.Row row : rows) {
                totalInterest += row.interest();
            }

            Status status;
            if (remaining.getOrDefault(r.vehicleId(), 0) == 0) {
                status = Status.WAIT_STOCK;
            } else if (c.financed() > left) {
                status = Status.WAIT_LIMIT;
            } else {
                status = Status.APPROVED;
                left -= c.financed();
                remaining.merge(r.vehicleId(), -1, Integer::sum);
            }
            decisions.put(r.id(), new Decision(r.id(), status, c.score(), grade, rate, c.financed(),
                    c.vehicle().buyout(), rows.get(0).payment(), totalInterest));
        }
        return new ArrayList<>(new TreeMap<>(decisions).values());
    }

    private static List<PaymentSchedule.Row> schedule(LeaseRequest r, long financed, long buyout, int rateBp) {
        return PaymentSchedule.of(r.scheduleType(), financed, buyout, rateBp, r.term()).build();
    }

    private static void check(LeaseRequest r) {
        check(r.id(), "id", 1, MAX_MONEY);
        check(r.vehicleId(), "vehicle_id", 1, MAX_MONEY);
        check(r.price(), "price", MIN_PRICE, MAX_MONEY / 100);
        check(r.advancePct(), "advance_pct", 0, 90);
        check(r.term(), "term", 1, 120);
        check(r.yearsActive(), "years_active", 0, 1000);
        check(r.annualRevenue(), "annual_revenue", 1, MAX_MONEY);
        check(r.overdueCount(), "overdue_count", 0, 1_000_000);
    }

    private static void check(long value, String name, long low, long high) {
        if (value < low || value > high) {
            throw new IllegalArgumentException(
                    "Поле " + name + ": ожидается целое число от " + low + " до " + high);
        }
    }
}
