package lease;

/** Автобус. */
public final class Bus extends Vehicle {
    public Bus(long price) {
        super(price);
    }

    @Override
    public int liquidity() {
        return 3;
    }

    @Override
    public int buyoutPercent() {
        return 3;
    }
}
