package lease;

import java.util.ArrayList;
import java.util.List;

/** График платежей. Шаблонный метод build(): общий цикл и закрытие последнего месяца. */
public abstract class PaymentSchedule {
    public record Row(int month, long principal, long interest, long balance) {
        public long payment() {
            return principal + interest;
        }
    }

    protected final long financed;
    protected final long buyout;
    protected final int term;
    protected final double monthlyRate;

    protected PaymentSchedule(long financed, long buyout, int rateBp, int term) {
        this.financed = financed;
        this.buyout = buyout;
        this.term = term;
        this.monthlyRate = (double) rateBp / 10000 / 12;
    }

    /** Тело долга в обычном (не последнем) месяце. */
    protected abstract long principal(long interest);

    public final List<Row> build() {
        List<Row> rows = new ArrayList<>(term);
        long balance = financed;
        for (int month = 1; month <= term; month++) {
            long interest = roundHalfUp(balance * monthlyRate);
            long principal = month == term ? balance - buyout : principal(interest);
            balance -= principal;
            rows.add(new Row(month, principal, interest, balance));
        }
        return rows;
    }

    protected static long roundHalfUp(double x) {
        return (long) Math.floor(x + 0.5);
    }

    public static PaymentSchedule of(String type, long financed, long buyout, int rateBp, int term) {
        return switch (type) {
            case "ANNUITY" -> new AnnuitySchedule(financed, buyout, rateBp, term);
            case "LINEAR" -> new LinearSchedule(financed, buyout, rateBp, term);
            default -> throw new IllegalArgumentException("Неизвестный тип графика: " + type);
        };
    }
}
