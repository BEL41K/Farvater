package lease;

/** Равные доли тела долга. */
public final class LinearSchedule extends PaymentSchedule {
    private final long part;

    public LinearSchedule(long financed, long buyout, int rateBp, int term) {
        super(financed, buyout, rateBp, term);
        this.part = (financed - buyout) / term;
    }

    @Override
    protected long principal(long interest) {
        return part;
    }
}
