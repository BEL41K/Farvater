package lease;

/** Техника: категория задаёт ликвидность и долю выкупного платежа. */
public abstract class Vehicle {
    protected final long price;

    protected Vehicle(long price) {
        this.price = price;
    }

    public abstract int liquidity();

    public abstract int buyoutPercent();

    public long advance(int advancePct) {
        return price * advancePct / 100;
    }

    public long financed(int advancePct) {
        return price - advance(advancePct);
    }

    public long buyout() {
        return price * buyoutPercent() / 100;
    }
}
