package lease;

/** Фургон. */
public final class Van extends Vehicle {
    public Van(long price) {
        super(price);
    }

    @Override
    public int liquidity() {
        return 4;
    }

    @Override
    public int buyoutPercent() {
        return 5;
    }
}
