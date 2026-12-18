package lease;

/** Равные платежи. Степень считается умножением, чтобы совпадать с Python до бита. */
public final class AnnuitySchedule extends PaymentSchedule {
    private final long payment;

    public AnnuitySchedule(long financed, long buyout, int rateBp, int term) {
        super(financed, buyout, rateBp, term);
        double k = 1.0;
        for (int m = 0; m < term; m++) {
            k *= 1 + monthlyRate;
        }
        this.payment = roundHalfUp((financed * k - buyout) * monthlyRate / (k - 1));
    }

    @Override
    protected long principal(long interest) {
        return payment - interest;
    }
}
